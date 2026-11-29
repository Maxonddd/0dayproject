from log_agent import LogAgent

agent = LogAgent()

log = (
    "Failed password for agent_test "
    "from 192.168.1.80 port 54231 ssh2"
)

result = agent.process_line(log)

print(result)