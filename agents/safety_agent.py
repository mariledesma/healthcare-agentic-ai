from research.radiology import verify

class SafetyAgent:
    def evaluate(self, case, proposal):
        return verify(case,proposal,temporal=True)
