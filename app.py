import os
import time
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai import types
from google.genai.errors import ServerError

# 1. Load API key from .env and initialize Gemini client
load_dotenv()
api_key = os.getenv("GEMINI_API_KEY")

st.set_page_config(
    page_title="Mangaluru Local Heritage Explorer",
    page_icon="🏛️",
    layout="centered",
)
st.title("🏛️ Mangaluru Local Heritage Explorer Bot")
st.caption("Discover nearby heritage sites in Mangaluru, their specialties, and what to explore next!")

if not api_key:
    st.error("Missing GEMINI_API_KEY in your .env file. Add GEMINI_API_KEY=your_key and restart Streamlit.")
    st.stop()

client = genai.Client(api_key=api_key)

# 2. Structured Mangaluru heritage guide dataset
MANGALURU_ZONES = {
    "Boloor / Sultan Battery": {
        "nearby": ["Sultan Battery (Boloor)", "Kudroli Gokarnanatheshwara Temple", "Urwa Marigudi Temple"],
        "next_stop": "Kadri Manjunatha Temple (~5–6 km east)",
        "specialties": (
            "- **Sultan Battery (Boloor):** 18th-century watchtower built by Tipu Sultan along the Gurupura riverfront to guard against naval raids.\n"
            "- **Kudroli Gokarnanatheshwara Temple:** Known for its Dravidian-style architecture, golden-hued interiors, and vibrant Dasara celebrations.\n"
            "- **Urwa Marigudi Temple:** Historic local shrine reflecting coastal Tulunadu folk and temple traditions."
        ),
    },
    "Kadri": {
        "nearby": ["Kadri Manjunatha Temple", "Kadri Hill Park & Gomukha", "Kudroli Gokarnanatheshwara Temple"],
        "next_stop": "Light House Hill / St. Aloysius Chapel (~3–4 km south)",
        "specialties": (
            "- **Kadri Manjunatha Temple:** Ancient hilltop temple famous for its bronze idol of Lokeshwara and natural spring tanks (*tirthas*).\n"
            "- **Kadri Hill Park & Gomukha:** Scenic hillside spot featuring the traditional cow-head (*Gomukha*) water spout."
        ),
    },
    "Hampankatta / Light House Hill": {
        "nearby": ["St. Aloysius Chapel", "Light House Hill", "Milagres Church"],
        "next_stop": "Mangaladevi Temple (~3 km south)",
        "specialties": (
            "- **St. Aloysius Chapel:** Celebrated for extensive frescoes and paintings covering the walls and ceiling.\n"
            "- **Light House Hill:** Historic coastal vantage point overlooking Mangaluru's port and Arabian Sea."
        ),
    },
    "Mangaladevi / Jeppu": {
        "nearby": ["Mangaladevi Temple", "St. Sebastian / Jeppu riverside area", "Light House Hill"],
        "next_stop": "Sultan Battery in Boloor (~7–8 km north)",
        "specialties": (
            "- **Mangaladevi Temple:** Historic shrine from which the city of Mangaluru takes its name, built in traditional Kerala-Tulunadu style."
        ),
    },
    "Kudroli / Mannagudda": {
        "nearby": ["Kudroli Gokarnanatheshwara Temple", "Sultan Battery", "Kadri Manjunatha Temple"],
        "next_stop": "Hampankatta / Light House Hill (~3–4 km south)",
        "specialties": (
            "- **Kudroli Gokarnanatheshwara Temple:** Landmark temple in the heart of the area with grand gopuram and festive lighting."
        ),
    },
    "Outer / Day-Trip (Kateel / Moodabidri)": {
        "nearby": [
            "Kateel Sri Durgaparameshwari Temple (Nandini River island)",
            "Thousand Pillar Basadi (Saavira Kambada Basadi, Moodabidri)",
            "Venur Gomateshwara Statue",
        ],
        "next_stop": "Return toward Kadri Manjunatha Temple or Sultan Battery in Mangaluru city",
        "specialties": (
            "- **Kateel Sri Durgaparameshwari Temple (~29 km from Mangaluru):** Built on a scenic islet in the middle of the Nandini River with a Kerala-style sloped-roof sanctum and a famous temple Yakshagana troupe (*Kateel Mela*).\n"
            "- **Thousand Pillar Basadi, Moodabidri (~34 km from Mangaluru):** 15th-century Jain temple (*Tribhuvana Tilaka Chudamani*) built in 1430 CE, famous for 1,000 uniquely carved granite pillars, a 50-foot monolithic *Manasthambha*, and an 8-foot *panchadhatu* Chandranatha idol.\n"
            "- **Venur Gomateshwara Statue (~53 km from Mangaluru):** 38-foot (12-meter) monolithic Bahubali statue on the banks of the Phalguni River, erected in 1604 CE by the Jain ruler Timmanna Ajila."
        ),
    },
}

SYSTEM_PROMPT = """
You are an accurate, helpful Local Heritage Explorer for Mangaluru (Mangalore) and the Tulunadu / coastal Karnataka region.
When a user shares where they are or asks about a heritage site:
1. Cover EVERY listed nearby local heritage place in full—do not stop after the introduction.
2. For each place, clearly explain its historical background, architectural or cultural specialty, and a quick visiting tip.
3. End with a clear "Next Stop to Continue Exploring" recommendation showing how to continue their route.
4. Keep responses well-structured with bold headings and bullet points, historically grounded, and focused on heritage and local travel.
If asked about topics completely unrelated to heritage, culture, history, or local travel, politely steer back to Mangaluru heritage.
"""


def local_fallback_guide(prompt_text: str, selected_zone: str) -> str:
    zone = MANGALURU_ZONES.get(selected_zone, MANGALURU_ZONES["Boloor / Sultan Battery"])
    return (
        f"Here is the complete heritage guide for **{selected_zone}**:\n\n"
        f"**Nearby Heritage Sites:** {', '.join(zone['nearby'])}\n\n"
        f"**Specialties & Historical Highlights:**\n{zone['specialties']}\n\n"
        f"**Next Stop to Continue Exploring:** {zone['next_stop']}"
    )


# 3. Sidebar controls: "Where are you?" quick helper & clear chat button
with st.sidebar:
    st.header("📍 Where Are You?")
    current_area = st.selectbox("Select your current spot in Mangaluru:", list(MANGALURU_ZONES.keys()))
    if st.button("Suggest Nearby & Next Stop", use_container_width=True):
        zone_info = MANGALURU_ZONES[current_area]
        auto_prompt = (
            f"I am currently at {current_area} in Mangaluru. "
            f"Give me a complete guide to all of these nearby heritage sites: {', '.join(zone_info['nearby'])}. "
            f"Explain each site's history, specialty, and visiting tip, and then suggest my next stop ({zone_info['next_stop']}) to keep exploring."
        )
        st.session_state.pending_prompt = auto_prompt

    st.divider()
    if st.button("Clear Chat", use_container_width=True):
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "Namaskara! Tell me where you are in Mangaluru or ask about Sultan Battery, Kadri Temple, Kudroli Temple, Mangaladevi Temple, or Kateel Temple.",
            }
        ]
        st.rerun()

# 4. Initialize conversation history
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": "Namaskara! Tell me where you are in Mangaluru or ask about Sultan Battery, Kadri Temple, Kudroli Temple, Mangaladevi Temple, or Kateel Temple.",
        }
    ]

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

# 5. Accept either sidebar button prompt or typed chat input
typed_prompt = st.chat_input("Where are you in Mangaluru, or which heritage site do you want to explore?")
user_prompt = st.session_state.pop("pending_prompt", None) or typed_prompt

if user_prompt:
    st.session_state.messages.append({"role": "user", "content": user_prompt})
    with st.chat_message("user"):
        st.markdown(user_prompt)

    with st.chat_message("assistant"):
        with st.spinner("Finding nearby heritage places and specialties..."):
            history_contents = []
            for m in st.session_state.messages[-6:]:
                role = "user" if m["role"] == "user" else "model"
                history_contents.append(
                    types.Content(role=role, parts=[types.Part.from_text(text=m["content"])])
                )

            reply = None
            models_to_try = ["gemini-3.8-flash", "gemini-3.5-flash-lite"]

            for model_name in models_to_try:
                for attempt in range(2):
                    try:
                        response = client.models.generate_content(
                            model=model_name,
                            contents=history_contents,
                            config=types.GenerateContentConfig(
                                system_instruction=SYSTEM_PROMPT,
                                temperature=0.4,
                                max_output_tokens=1500,
                            ),
                        )
                        candidate_text = (response.text or "").strip()
                        if candidate_text:
                            reply = candidate_text
                            break
                    except ServerError:
                        if attempt == 0:
                            time.sleep(1.5)
                        continue
                    except Exception:
                        break
                if reply:
                    break

            if not reply:
                reply = local_fallback_guide(user_prompt, current_area)

            st.markdown(reply)
            st.session_state.messages.append({"role": "assistant", "content": reply})
            