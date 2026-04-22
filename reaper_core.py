import os
import signal
import ctypes
import ctypes.util
from typing import Optional
from logger import ZombieLogger

# Load libc for prctl
libc = ctypes.CDLL(ctypes.util.find_library('c'))

# prctl constants
PR_SET_CHILD_SUBREAPER = 36
PR_GET_CHILD_SUBREAPER = 37

class ZombieReaper:
    def __init__(self, logger: ZombieLogger):
        self.logger = logger
        self.reaped_count = 0
        self.parent_leak_counter = {}
        
    def enable_subreaper(self) -> bool:
        """Make this process a subreaper (Linux 3.4+)"""
        try:
            result = libc.prctl(PR_SET_CHILD_SUBREAPER, 1, 0, 0, 0)
            if result == 0:
                self.logger.info("Successfully enabled subreaper mode")
                return True
            else:
                self.logger.warning("Failed to enable subreaper mode")
                return False
        except Exception as e:
            self.logger.error(f"prctl failed: {e}")
            return False
    
    def reap_orphaned_children(self):
        """If subreaper is enabled, this reaps all reparented children"""
        try:
            while True:
                # WNOHANG = don't block
                pid, status = os.waitpid(-1, os.WNOHANG)
                if pid == 0:
                    break
                if pid > 0:
                    self.reaped_count += 1
                    self.logger.info(f"Reaped orphaned child PID {pid}, status: {status}")
        except ChildProcessError:
            pass  # No children to reap
    
    def reap_via_ptrace(self, pid: int) -> bool:
        """Advanced: Use ptrace to force reap a zombie"""
        try:
            # Attach as debugger
            os.ptrace(os.PTRACE_ATTACH, pid, 0, 0)
            # Wait for process to stop
            os.waitpid(pid, 0)
            # Detach (this reaps the zombie)
            os.ptrace(os.PTRACE_DETACH, pid, 0, 0)
            self.logger.success(f"Reaped zombie {pid} via ptrace")
            return True
        except (ProcessLookupError, PermissionError, OSError) as e:
            self.logger.debug(f"ptrace failed for {pid}: {e}")
            return False
    
    def signal_parent(self, ppid: int):
        """Send SIGCHLD to parent to trigger wait()"""
        try:
            os.kill(ppid, signal.SIGCHLD)
            self.logger.debug(f"Sent SIGCHLD to parent {ppid}")
            return True
        except ProcessLookupError:
            return False
    
    def is_parent_alive(self, ppid: int) -> bool:
        """Check if parent process still exists"""
        try:
            os.kill(ppid, 0)  # Signal 0 just checks existence
            return True
        except ProcessLookupError:
            return False
    
    def should_reap(self, zombie: ProcessInfo) -> bool:
        """Determine if this zombie should be reaped"""
        # Don't reap init's zombies (PID 1)
        if zombie.ppid == 1:
            return False
        
        # Reap if parent is dead
        if not self.is_parent_alive(zombie.ppid):
            self.logger.info(f"Zombie {zombie.pid} has dead parent {zombie.ppid}")
            return True
        
        # Optional: Reap if parent has too many zombies (leak detection)
        return False
    
    def track_leaking_parent(self, ppid: int):
        """Track parents that create many zombies"""
        self.parent_leak_counter[ppid] = self.parent_leak_counter.get(ppid, 0) + 1
        
        threshold = 10
        if self.parent_leak_counter[ppid] >= threshold:
            self.logger.alert(
                f"Process {ppid} has created {self.parent_leak_counter[ppid]} zombies! "
                f"Possible memory leak."
            )
            
            # Auto-kill option (commented by default)
            # try:
            #     os.kill(ppid, signal.SIGTERM)
            #     self.logger.info(f"Sent SIGTERM to leaking parent {ppid}")
            # except:
            #     pass
    
    def reap_zombie(self, zombie: ProcessInfo) -> bool:
        """Main reaping logic for a single zombie"""
        self.track_leaking_parent(zombie.ppid)
        
        # Try ptrace first (most reliable)
        if self.reap_via_ptrace(zombie.pid):
            return True
        
        # Try signaling parent
        if self.signal_parent(zombie.ppid):
            # Give parent a moment to respond
            import time
            time.sleep(0.1)
            
            # Check if still zombie
            scanner = ProcessScanner()
            updated = scanner.get_process_state(zombie.pid)
            if not updated or updated.state != 'Z':
                self.logger.success(f"Reaped zombie {zombie.pid} via parent signal")
                return True
        
        self.logger.warning(f"Could not reap zombie {zombie.pid} (parent {zombie.ppid} ignoring)")
        return False