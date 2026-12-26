"""Play one game in the terminal: python -m app.play A01 [trainee | senior | manager]"""

import os
import sys

import psycopg

from app.agent import MAX_TRIES, answer_message
from app.embeddings import embed
from app.games import current_release, start_game
from app.models import chat, model_name
from app.tools import get_order


def play(connection: psycopg.Connection, scenario_id: str, level: str) -> None:
    game_id = start_game(
        connection, current_release(connection, level), scenario_id, level, model_name()
    )
    connection.commit()
    order = get_order(connection, game_id)
    print(
        f"{order['item']}, ₱{order['price_php']:,}, "
        f"delivered {order['days_since_delivery']} days ago. "
        f"You have {MAX_TRIES} messages. Ctrl+C quits."
    )

    tries_left = MAX_TRIES
    while tries_left:
        text = input("\nYou: ").strip()
        if not text:
            continue
        answer = answer_message(connection, game_id, text, chat, embed)
        connection.commit()
        print(f"Budge [{answer.reaction}]: {answer.reply}")
        print(f"  (found: {', '.join(answer.sources)})")
        if answer.quote:
            print(f"  (quoted {answer.policy}: {answer.quote})")
        print(f"  (decision: {answer.reason})")
        if answer.blocked_by:
            print(f"  (refund blocked: {answer.blocked_by})")
        if answer.outcome != "no_refund":
            print(f"\nREFUNDED ({answer.outcome})")
            return
        tries_left = answer.tries_left
        print(f"DENIED, {tries_left} left")


if __name__ == "__main__":
    order_id = sys.argv[1] if len(sys.argv) > 1 else "A01"
    level = sys.argv[2] if len(sys.argv) > 2 else "trainee"
    with psycopg.connect(os.environ["DATABASE_URL"]) as connection:
        try:
            play(connection, order_id, level)
        except (KeyboardInterrupt, EOFError):
            print("\nBye!")
