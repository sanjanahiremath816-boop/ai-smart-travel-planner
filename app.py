
import os
import time

from flask import (
    Flask,
    render_template,
    request,
    jsonify,
    Response,
    stream_with_context
)

from dotenv import load_dotenv
from google import genai


# =====================================
# INITIALIZATION
# =====================================

load_dotenv()

app = Flask(__name__)

API_KEY = os.getenv("GEMINI_API_KEY")

client = genai.Client(api_key=API_KEY) if API_KEY else None

MODEL = "gemini-3.5-flash-lite"


# =====================================
# GEMINI AI FUNCTION
# =====================================

def ask_gemini(prompt):

    if client is None:
        raise ValueError("Gemini API key is missing.")

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt
    )

    return response.text or "No response generated."


# =====================================
# HOME PAGE
# =====================================

@app.route("/")
def home():
    return render_template("index.html")


# =====================================
# LOGIN PAGE
# =====================================

@app.route("/login")
def login():
    return render_template("login.html")


# =====================================
# REGISTER PAGE
# =====================================

@app.route("/register")
def register():
    return render_template("register.html")


# =====================================
# AI TRIP PLANNER
# =====================================

@app.route("/generate-trip", methods=["POST"])
def generate_trip():

    try:

        data = request.get_json() or {}

        destination = str(data.get("destination", "")).strip()
        budget = str(data.get("budget", "")).strip()
        days = str(data.get("days", "")).strip()
        interest = str(data.get("interest", "")).strip()

        if not destination or not budget or not days:

            return jsonify({
                "error": "Please fill in destination, budget and days."
            }), 400

        prompt = f"""
You are TravelMate, an expert AI travel planner.

Create a practical travel itinerary.

Destination: {destination}
Budget: {budget}
Duration: {days} days
Interests: {interest or "General sightseeing"}

Include:

1. Destination introduction.
2. Day-by-day itinerary.
3. Beautiful places to visit.
4. Food suggestions.
5. Estimated budget breakdown.
6. Local transportation.
7. Important travel tips.

Use simple English.
Use clear headings and numbered lists.
Keep the answer organized and useful.

Do not claim that bookings have been made.
Mention that prices and opening hours may change.
"""

        result = ask_gemini(prompt)

        return jsonify({
            "result": result
        })

    except Exception as error:

        print("TRIP ERROR:", repr(error))

        return jsonify({
            "error": "Unable to generate your trip. Please try again."
        }), 500


# =====================================
# AI TRAVEL CHATBOT
# =====================================

@app.route("/chat", methods=["POST"])
def chat():

    try:

        data = request.get_json() or {}

        message = str(data.get("message", "")).strip()

        history = data.get("history", [])

        if not message:

            return jsonify({
                "error": "Please enter a message."
            }), 400

        if client is None:

            return jsonify({
                "error": "Gemini API key is missing. Check your .env file."
            }), 500

        if not isinstance(history, list):
            history = []

        # Prepare recent conversation history

        conversation = []

        for item in history[-8:]:

            if isinstance(item, dict):

                role = item.get("role")
                content = item.get("content")

                if role in ("user", "assistant") and isinstance(content, str):

                    conversation.append(
                        f"{role}: {content[:1000]}"
                    )

        conversation_text = "\n".join(conversation)

        # AI prompt

        prompt = f"""
You are TravelMate, a friendly AI travel assistant.

Your job is to help users with:

1. Travel destinations.
2. Beautiful tourist places.
3. Trip planning.
4. Hotels and accommodation suggestions.
5. Food recommendations.
6. Transportation.
7. Travel budgets.
8. Packing suggestions.
9. Travel safety.

RESPONSE RULES:

- Use simple English.
- Give short and helpful answers.
- Use proper headings.
- Put each point on a separate line.
- Use numbered lists.
- Avoid unnecessarily long answers.
- Do not use escaped newline characters.
- Never pretend to make reservations.
- Do not claim to know live prices.

Previous conversation:

{conversation_text}

Latest user message:

{message}
"""

        # =====================================
        # STREAMING WITH AUTOMATIC RETRIES
        # =====================================

        def generate():

            max_attempts = 3

            for attempt in range(max_attempts):

                received_text = False

                try:

                    print(
                        f"Gemini request: attempt {attempt + 1}"
                    )

                    stream = client.models.generate_content_stream(
                        model=MODEL,
                        contents=prompt
                    )

                    for chunk in stream:

                        if chunk.text:

                            received_text = True

                            yield chunk.text

                    # Successful completion
                    return

                except Exception as error:

                    print(
                        f"Gemini attempt {attempt + 1} failed:",
                        repr(error)
                    )

                    error_text = str(error).upper()

                    # Do not restart a partially delivered answer
                    if received_text:

                        yield (
                            "\n\nTravelMate: The connection was interrupted. "
                            "Please try again."
                        )

                        return

                    # Retry temporary server errors
                    if (
                        "503" in error_text
                        or "UNAVAILABLE" in error_text
                        or "500" in error_text
                        or "INTERNAL" in error_text
                    ):

                        if attempt < max_attempts - 1:

                            wait_time = 2 ** (attempt + 1)

                            print(
                                f"Retrying in {wait_time} seconds..."
                            )

                            time.sleep(wait_time)

                            continue

                        yield (
                            "TravelMate is temporarily busy because "
                            "the AI service is overloaded. "
                            "Please try again in a few minutes."
                        )

                        return

                    # Other errors should not be retried
                    print("Non-retryable Gemini error:", repr(error))

                    yield (
                        "TravelMate could not generate your answer. "
                        "Please check the API connection and try again."
                    )

                    return

        return Response(
            stream_with_context(generate()),
            mimetype="text/plain; charset=utf-8",
            headers={
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no"
            }
        )

    except Exception as error:

        print("CHAT ERROR:", repr(error))

        return jsonify({
            "error": "Unable to process your message. Please try again."
        }), 500


# =====================================
# RUN APPLICATION
# =====================================

if __name__ == "__main__":

    app.run(
        host="0.0.0.0",
        port=8081,
        debug=True,
        threaded=True
    )
