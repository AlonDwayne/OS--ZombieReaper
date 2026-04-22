#!/usr/bin/env python3
import os
import time
import signal
import argparse
import daemon  # python-daemon library
from scanner import ProcessScanner
from reaper_core import ZombieReaper
from logger import ZombieLogger

class ZombieWatchdog:
    def __init__(self, interval: int = 2, interactive: bool = False):
        self.interval = interval
        self.interactive = interactive
        self.scanner = ProcessScanner()
        self.logger = ZombieLogger(use_syslog=not interactive, log_file="/var/log/zombie_reaper.log")
        self.reaper = ZombieReaper(self.logger)
        self.running = True
        
    def setup_signal_handlers(self):
        """Handle graceful shutdown"""
        def shutdown(signum, frame):
            self.logger.info(f"Received signal {signum}, shutting down...")
            self.running = False
        
        signal.signal(signal.SIGTERM, shutdown)
        signal.signal(signal.SIGINT, shutdown)
    
    def run_once(self):
        """Single scan & reap cycle"""
        zombies = self.scanner.scan_zombies()
        
        if zombies:
            self.logger.debug(f"Found {len(zombies)} zombie(s)")
            
            for zombie in zombies:
                self.logger.warning(
                    f"Zombie detected: PID={zombie.pid}, "
                    f"PPID={zombie.ppid}, name={zombie.name}"
                )
                
                if self.reaper.should_reap(zombie):
                    self.reaper.reap_zombie(zombie)
                else:
                    self.logger.debug(f"Skipping zombie {zombie.pid} (parent alive)")
        
        # If subreaper mode is enabled, also reap orphans
        self.reaper.reap_orphaned_children()
    
    def run_interactive(self):
        """Interactive mode with live display"""
        self.logger.info("Starting ZombieReaper in INTERACTIVE mode")
        self.logger.info("Press Ctrl+C to exit")
        
        # Try to enable subreaper
        self.reaper.enable_subreaper()
        
        while self.running:
            os.system('clear' if os.name == 'posix' else 'cls')
            print("\n" + "="*60)
            print("🧟 ZOMBIEREAPER - Process Monitor")
            print("="*60)
            
            zombies = self.scanner.scan_zombies()
            
            if not zombies:
                print("\n✅ No zombie processes found!")
            else:
                print(f"\n⚠️  Found {len(zombies)} zombie(s):\n")
                print(f"{'PID':<8} {'PPID':<8} {'Name':<20} {'Status':<10}")
                print("-"*60)
                
                for z in zombies:
                    should_reap = self.reaper.should_reap(z)
                    status = "Will reap" if should_reap else "Skipping"
                    print(f"{z.pid:<8} {z.ppid:<8} {z.name[:20]:<20} {status:<10}")
            
            print(f"\n📊 Stats: {self.reaper.reaped_count} total zombies reaped")
            print(f"⏱️  Last scan: {time.strftime('%H:%M:%S')}")
            
            # Perform actual reaping
            self.run_once()
            time.sleep(self.interval)
    
    def run_daemon(self):
        """Run as background daemon"""
        self.logger.info("Starting ZombieReaper in DAEMON mode")
        
        # Enable subreaper
        if self.reaper.enable_subreaper():
            self.logger.info("Running in subreaper mode (automatic orphan reaping)")
        
        while self.running:
            self.run_once()
            time.sleep(self.interval)

def main():
    parser = argparse.ArgumentParser(description="ZombieReaper - Aggressive Process Cleaner")
    parser.add_argument("-i", "--interactive", action="store_true", 
                       help="Run in interactive mode (with display)")
    parser.add_argument("-d", "--daemon", action="store_true",
                       help="Run as background daemon")
    parser.add_argument("-t", "--interval", type=int, default=2,
                       help="Scan interval in seconds (default: 2)")
    parser.add_argument("--no-subreaper", action="store_true",
                       help="Disable subreaper mode")
    
    args = parser.parse_args()
    
    # Need root for ptrace operations
    if os.geteuid() != 0:
        print("⚠️  Warning: Not running as root. Some features (ptrace) may not work.")
        print("   Run with sudo for full functionality.\n")
    
    watchdog = ZombieWatchdog(interval=args.interval, interactive=args.interactive)
    watchdog.setup_signal_handlers()
    
    if args.daemon:
        with daemon.DaemonContext():
            watchdog.run_daemon()
    elif args.interactive:
        watchdog.run_interactive()
    else:
        # Default: run once then exit (for cron/systemd)
        watchdog.run_once()
        print(f"Scan complete. Reaped {watchdog.reaper.reaped_count} zombies.")

if __name__ == "__main__":
    main()