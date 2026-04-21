# test_openai.py
# Minimal call against api.openai.com that will flow through mitmdump
# because HTTPS_PROXY and SSL_CERT_FILE are set in the environment.
from openai import OpenAI

client = OpenAI()  # reads OPENAI_API_KEY, HTTPS_PROXY, SSL_CERT_FILE from env

response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Say hello in one short sentence."}],
)
print(response.choices[0].message.content)