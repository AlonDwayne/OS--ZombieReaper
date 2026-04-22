import syslog
import datetime
from enum import Enum
from typing import Optional

class LogLevel(Enum):
    DEBUG = 0
    INFO = 1
    WARNING = 2
    ERROR = 3
    ALERT = 4
    SUCCESS = 5

class ZombieLogger:
    def __init__(self, use_syslog: bool = True, log_file: Optional[str] = None):
        self.use_syslog = use_syslog
        self.log_file = log_file
        
        if use_syslog:
            syslog.openlog('zombie_reaper', syslog.LOG_PID, syslog.LOG_DAEMON)
    
    def _log(self, level: LogLevel, message: str):
        timestamp = datetime.datetime.now().isoformat()
        formatted = f"[{timestamp}] [{level.name}] {message}"
        
        # Console output
        if level == LogLevel.ALERT:
            print(f"\033[91m⚠️  {formatted}\033[0m")  # Red
        elif level == LogLevel.SUCCESS:
            print(f"\033[92m✓ {formatted}\033[0m")    # Green
        elif level == LogLevel.WARNING:
            print(f"\033[93m⚠ {formatted}\033[0m")    # Yellow
        else:
            print(formatted)
        
        # Syslog
        if self.use_syslog:
            syslog_map = {
                LogLevel.DEBUG: syslog.LOG_DEBUG,
                LogLevel.INFO: syslog.LOG_INFO,
                LogLevel.WARNING: syslog.LOG_WARNING,
                LogLevel.ERROR: syslog.LOG_ERR,
                LogLevel.ALERT: syslog.LOG_ALERT,
                LogLevel.SUCCESS: syslog.LOG_INFO,
            }
            syslog.syslog(syslog_map[level], message)
        
        # File logging
        if self.log_file:
            with open(self.log_file, 'a') as f:
                f.write(formatted + '\n')
    
    def debug(self, msg): self._log(LogLevel.DEBUG, msg)
    def info(self, msg): self._log(LogLevel.INFO, msg)
    def warning(self, msg): self._log(LogLevel.WARNING, msg)
    def error(self, msg): self._log(LogLevel.ERROR, msg)
    def alert(self, msg): self._log(LogLevel.ALERT, msg)
    def success(self, msg): self._log(LogLevel.SUCCESS, msg)