"""Rock-paper-scissors rules. Santa throws fairly; the game decides when he lets you win."""
THROWS = ("rock", "paper", "scissors")
BEATS = {"rock": "scissors", "paper": "rock", "scissors": "paper"}


def rps_result(player: str, santa: str) -> str:
    if player == santa:
        return "tie"
    return "win" if BEATS[player] == santa else "lose"


def santa_throw(rng) -> str:
    return rng.choice(THROWS)

