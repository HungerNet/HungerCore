class Buffer:
    '''Keeps the most recent messages; the oldest are dropped past ``limit`` (None = no limit).'''

    def __init__(self, enabled=True, limit=1000):
        if limit is not None and limit < 1:
            raise ValueError('limit must be at least 1, or None for no limit')

        self.enabled = enabled
        self.limit = limit
        self.captured = []

    def enable(self): self.enabled = True

    def disable(self): self.enabled = False

    def toggle(self): self.enabled = not self.enabled

    def append(self, message):
        self.captured.append(message)
        if self.limit is not None and len(self.captured) > self.limit:
            del self.captured[:-self.limit]

    def clear(self): self.captured = []

    def printCaptured(self):
        for msg in self.captured:
            print(msg)
    
    def flush(self):
        self.printCaptured()
        self.clear()