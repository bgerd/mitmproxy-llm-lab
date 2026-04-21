# test_openai.py
# Minimal call against api.openai.com that will flow through mitmdump
# because HTTPS_PROXY and SSL_CERT_FILE are set in the environment.
from openai import OpenAI

client = OpenAI()  # reads OPENAI_API_KEY, HTTPS_PROXY, SSL_CERT_FILE from env

stream = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Count to five slowly."}],
    stream=True,
)
for chunk in stream:
    print(chunk.choices[0].delta.content or "", end="", flush=True)