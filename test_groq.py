
import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

client = Groq(
    api_key=os.environ["GROQ_API_KEY"]
)

response = client.chat.completions.create(
    model=os.environ["GROQ_MODEL"],
    messages=[
        {
            "role": "user",
            "content": (
                "You are ReturnShield AI. "
                "Explain three possible causes "
                "of wireless headphones being returned."
            )
        }
    ]
)

print("Groq API connected successfully!")
print()
print(response.choices[0].message.content)
