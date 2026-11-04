"""Script to verify live Gemini API connectivity using local .env credentials.

Usage:
    python backend/scripts/test_gemini_connection.py
"""

import os
import sys
from dotenv import load_dotenv

from app.llm.client import GeminiClient, GeminiClientError, GeminiConfigError


def main() -> None:
    """Test actual Gemini API connection if GEMINI_API_KEY is configured."""
    load_dotenv()

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key or not api_key.strip() or api_key.strip() == "your_api_key_here":
        print("GEMINI_API_KEY is not configured in your environment or backend/.env file.")
        print("To test the live Gemini connection:")
        print("  1. Copy backend/.env.example to backend/.env")
        print("  2. Set GEMINI_API_KEY=your_actual_api_key in backend/.env")
        print("  3. Run: python backend/scripts/test_gemini_connection.py")
        sys.exit(0)

    try:
        client = GeminiClient()
        print(f"Attempting live connection to Gemini with model '{client.model}'...")
        prompt = "Reply with exactly: RepoSherpa Gemini connection successful."
        response = client.generate_text(prompt)

        print("\n--- Live Gemini Response ---")
        print(response.text.strip())
        print("----------------------------")
        print(f"Connection verification succeeded! Model: {response.model}")
    except GeminiConfigError as exc:
        print(f"Configuration error: {exc}")
        sys.exit(1)
    except GeminiClientError as exc:
        print(f"Live API error: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()

