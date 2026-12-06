# Fake LLM for tests, no network or key needed.


class FakeLLM:
    name = "fake"

    # outputs: list of dicts (or errors to raise), one used per structured() call
    def __init__(self, outputs, text_out=None):
        self.outputs, self.calls, self.text_out, self.prompts = list(outputs), 0, text_out, []

    def structured(self, system, user, tool_name, schema):
        self.calls += 1
        self.prompts.append(user)
        out = self.outputs.pop(0)
        if isinstance(out, Exception):
            raise out
        return out

    def text(self, system, user):
        return self.text_out if self.text_out is not None else user
