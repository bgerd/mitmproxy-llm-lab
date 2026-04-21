# test_anthropic.py
# Minimal call against api.anthropic.com, routed through mitmdump via
# HTTPS_PROXY and trusted via SSL_CERT_FILE.
from anthropic import Anthropic

client = Anthropic()  # reads ANTHROPIC_API_KEY, HTTPS_PROXY, SSL_CERT_FILE

message = client.messages.create(
    model="claude-haiku-4-5",
    max_tokens=64,
    messages=[{"role": "user", "content": "Say hello in one short sentence."}],
)
print(message.content[0].text)