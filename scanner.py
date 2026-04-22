import os
from pathlib import Path
from dataclasses import dataclass
from typing import List, Optional

@dataclass
class ProcessInfo:
    pid: int
    ppid: int
    state: str
    name: str
    cmdline: str

class ProcessScanner:
    def __init__(self):
        self.proc_path = Path("/proc")
    
    def get_process_state(self, pid: int) -> Optional[ProcessInfo]:
        """Read process info from /proc/[pid]/stat"""
        stat_path = self.proc_path / str(pid) / "stat"
        
        if not stat_path.exists():
            return None
        
        try:
            with open(stat_path, 'r') as f:
                data = f.read().strip()
            
            # Parse: pid (comm) state ppid ...
            # Handle comm with spaces (enclosed in parentheses)
            parts = data.split()
            comm_end = data.rfind(')')
            comm = data[data.find('(')+1:comm_end]
            
            # Remaining fields after the command name
            remaining = data[comm_end+2:].split()
            
            return ProcessInfo(
                pid=pid,
                state=remaining[0],  # state is first after comm
                ppid=int(remaining[1]),
                name=comm,
                cmdline=self._get_cmdline(pid)
            )
        except (IOError, IndexError, ValueError):
            return None
    
    def _get_cmdline(self, pid: int) -> str:
        """Read full command line"""
        cmdline_path = self.proc_path / str(pid) / "cmdline"
        try:
            with open(cmdline_path, 'rb') as f:
                cmdline = f.read().replace(b'\x00', b' ').decode('utf-8', errors='ignore')
                return cmdline.strip()
        except:
            return ""
    
    def scan_zombies(self) -> List[ProcessInfo]:
        """Scan all processes and return zombies"""
        zombies = []
        
        for pid_dir in self.proc_path.iterdir():
            if not pid_dir.is_dir() or not pid_dir.name.isdigit():
                continue
            
            pid = int(pid_dir.name)
            proc_info = self.get_process_state(pid)
            
            if proc_info and proc_info.state == 'Z':
                zombies.append(proc_info)
        
        return zombies