class EventCollector:

    def __init__(self):
        self.events = []

    def add_event(self, event):
        self.events.append(event)
    
    def get_events_by_user(self, user_id):
        result = []

        for event in self.events:
            if event.user_id == user_id:
                result.append(event)

        return result
    
    def get_events_by_ip(self, ip_address):
        result = []

        for event in self.events:
            if event.ip_address == ip_address:
                result.append(event)

        return result