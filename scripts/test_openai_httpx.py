import httpx
from openai import OpenAI

http_client = httpx.Client(
    proxy="http://127.0.0.1:8080",
    verify="/Users/bgerd/.mitmproxy/mitmproxy-ca-cert.pem",
)
client = OpenAI(http_client=http_client)

response = client.chat.completions.create(
    model="gpt-4o-mini",
    messages=[{"role": "user", "content": "Say hello in one short sentence."}],
)
print(response.choices[0].message.content)