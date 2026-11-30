from scapy.all import sniff, conf, TCP
from pathlib import Path
import requests
import time
import os


conf.use_pcap = True


class NetworkMonitor:

    def __init__(self):
        self.interface = "lo"
        self.interval = 10
        self.baseline = 3.89
        self.threshold = 8.0

        self.packets = 0
        self.syn_packets = 0

        self.api_url = (
            "http://127.0.0.1:8000/city/telemetry"
        )

        self.asset_id = "IT-001"

        self.api_key = self.load_api_key()

        self.headers = {
            "X-Agent-Key": self.api_key
        }

        self.last_alert = 0
        self.alert_cooldown = 30

    def load_api_key(self):

        key = os.getenv("AGENT_API_KEY")

        if key:
            return key

        env_path = (
            Path(__file__).resolve().parents[1]
            / ".env"
        )

        for line in env_path.read_text().splitlines():

            if line.startswith("AGENT_API_KEY="):

                return line.split(
                    "=", 1
                )[1].strip().strip("\"'")

        raise RuntimeError("Agent API key missing")

    def process_packet(self, packet):

        if TCP in packet:

            self.packets += 1

            flags = int(packet[TCP].flags)

            if flags & 0x02 and not flags & 0x10:
                self.syn_packets += 1

    def send_telemetry(self, rate):

        payload = {
            "asset_id": self.asset_id,
            "destination_ip": "127.0.0.1",
            "telemetry": {
                "packet_rate": rate,
                "syn_packets": self.syn_packets,
                "packet_count": self.packets,
                "network_anomaly": 1
            }
        }

        try:

            response = requests.post(
                self.api_url,
                json=payload,
                headers=self.headers,
                timeout=5
            )

            response.raise_for_status()

            data = response.json()

            event = data.get("event", {})

            print(
                "[ALERT SENT] "
                f"Event: {event.get('event_type')} | "
                f"Risk: {event.get('risk_score')}",
                flush=True
            )

        except requests.RequestException as error:

            print(
                f"[API ERROR] {error}",
                flush=True
            )

    def measure(self):

        self.packets = 0
        self.syn_packets = 0

        start = time.monotonic()

        sniff(
            iface=self.interface,
            filter="tcp dst port 9001",
            timeout=self.interval,
            store=False,
            prn=self.process_packet
        )

        elapsed = time.monotonic() - start

        rate = self.packets / elapsed

        anomaly = rate > self.threshold

        status = (
            "ANOMALY" if anomaly else "NORMAL"
        )

        print(
            f"Packets: {self.packets} | "
            f"SYN: {self.syn_packets} | "
            f"Rate: {rate:.2f} pps | "
            f"Status: {status}",
            flush=True
        )

        now = time.monotonic()

        if anomaly:

            if (
                now - self.last_alert
                >= self.alert_cooldown
            ):

                self.send_telemetry(rate)
                self.last_alert = now

    def run(self):

        print("[+] SentinelFlow Network Monitor")
        print("[+] Real-time traffic monitoring")
        print("[+] Asset:", self.asset_id)
        print("[+] Baseline:", self.baseline)
        print("[+] Threshold:", self.threshold)

        while True:

            self.measure()


if __name__ == "__main__":

    try:

        NetworkMonitor().run()

    except KeyboardInterrupt:

        print("\n[+] Monitor stopped")
