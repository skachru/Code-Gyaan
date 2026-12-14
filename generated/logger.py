import datetime

class SimpleLogger:
    LEVELS = {'INFO': 1, 'WARNING': 2, 'ERROR': 3}

    def __init__(self, filename, level='INFO'):
        self.filename = filename
        self.level = level

    def log(self, message, level='INFO'):
        if self.LEVELS[level] >= self.LEVELS[self.level]:
            timestamp = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            with open(self.filename, 'a') as f:
                f.write(f'[{timestamp}] [{level}] {message}\n')

    def filter_logs(self, level):
        filtered_logs = []
        if level not in self.LEVELS:
            return filtered_logs
        min_level_value = self.LEVELS[level]
        try:
            with open(self.filename, 'r') as f:
                for line in f:
                    # Example line format: [2024-04-27 12:00:00] [INFO] message
                    parts = line.strip().split('] [')
                    if len(parts) >= 3:
                        log_level = parts[1].strip('[').strip(']')
                        if self.LEVELS.get(log_level, 0) >= min_level_value:
                            filtered_logs.append(line.strip())
        except FileNotFoundError:
            pass
        return filtered_logs
