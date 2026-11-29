from log_parser import LogParser

parser = LogParser()

logs = [
    "Failed password for admin from 192.168.1.50 port 54231 ssh2",
    "Accepted password for admin from 192.168.1.50 port 54231 ssh2",
    "Failed password for invalid user david from 10.0.0.5 port 12345 ssh2",
    "System started successfully"
]

for log in logs:
    print(parser.parse(log))