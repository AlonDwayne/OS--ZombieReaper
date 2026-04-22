#!/usr/bin/env python3
import os
import time
import sys
import signal

def create_zombie():
    """Create a zombie process for testing"""
    pid = os.fork()
    
    if pid == 0:
        # Child process - exits immediately
        print(f"🔧 Child process {os.getpid()} exiting...")
        sys.exit(0)
    else:
        # Parent process - never calls wait()
        print(f"📌 Parent PID: {os.getpid()}")
        print(f"🧟 Child PID: {pid} (now a zombie)")
        print(f"Run in another terminal: ps aux | grep defunct")
        print(f"Or run: python reaper.py -i")
        
        # Keep parent alive
        time.sleep(60)
        print("Parent exiting...")

def create_many_zombies(count=10):
    """Create multiple zombies to test leak detection"""
    children = []
    
    for i in range(count):
        pid = os.fork()
        if pid == 0:
            # Child exits
            sys.exit(0)
        else:
            children.append(pid)
    
    print(f"Created {count} zombies: {children}")
    print(f"Parent PID: {os.getpid()} (will NOT reap)")
    print("Press Ctrl+C to exit")
    
    try:
        time.sleep(300)
    except KeyboardInterrupt:
        print("\nExiting...")

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--many":
        create_many_zombies(int(sys.argv[2]) if len(sys.argv) > 2 else 10)
    else:
        create_zombie()