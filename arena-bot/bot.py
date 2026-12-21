"""My arena bot, version 2: hard to predict, hard to outbid, and insured.

Step 1 (version 1) bid a third of the value in the afternoon. Against other strong bots it lost the
slots it wanted. Version 2 keeps the same rooms logic and adds three things:
1. The price follows the market: what others paid yesterday (up to half of the need's value).
2. A cheap backup bid in another room, in case someone outbids the main bid.
3. A random choice among the three best slots, so even someone who reads this file cannot guess my slot.
"""

import random

_rng = random.SystemRandom()      # not seeded: nobody can repeat my random choices
PEAK = ("09:00", "13:00")         # most bots, and Matan's three, bid in the morning
MARKET_CAP = 0.5                  # follow the market price, but never above half of the need's value
BACKUP_SHARE = 10                 # a backup bid costs about a tenth of the need's value


def play(game, phase):
    """The arena calls this twice a day: first with phase "bids", then with phase "trading"."""
    if phase == "bids":
        bid_for_today(game)


def bid_for_today(game):
    market = game.see_market()
    status = game.my_status()
    if "rooms" not in market or "needs" not in status:          # no connection: skip this turn
        return
    today = market["round"] - 1                                  # needs count the days from 0 (Sunday)
    free = status["balance"] - status["open_bids_credits"]
    still_ahead = sum(n["value"] for n in status["needs"] if n["day"] >= today)
    todays = sorted((n for n in status["needs"] if n["day"] == today), key=lambda n: -n["value"])[:2]  # R4
    others_won = [w for w in market.get("last_winning_bids", []) if w.get("agent") != status.get("agent")]
    price_yesterday = market_price(others_won)
    reserve = free * (still_ahead - sum(n["value"] for n in todays)) // max(still_ahead, 1)  # for later days
    taken, won_bids = [], []

    for need in todays:                                          # 1. the main bid for each need
        slot = pick_slot(need, market["rooms"], taken, others_won)
        if slot is None:
            continue
        share = free * need["value"] // max(still_ahead, 1)
        follow = min(price_yesterday + 1, int(need["value"] * MARKET_CAP))
        credits = min(max(need["value"] // 3 + 1, follow), share, free)
        if credits >= 1 and place(game, need, slot, credits):
            taken.append(span(slot, need))
            won_bids.append(need)
            free -= credits

    for need in won_bids:                                        # 2. a cheap backup bid in another room
        credits = min(max(1, need["value"] // BACKUP_SHARE), free - reserve)
        slot = pick_slot(need, market["rooms"], taken, others_won, avoid_rooms={t[0] for t in taken})
        if slot is not None and credits >= 1 and place(game, need, slot, credits):
            taken.append(span(slot, need))
            free -= credits


def market_price(winners):
    """What the others paid yesterday: the second highest winning bid (the highest may be a one-off)."""
    prices = sorted((w.get("credits", 0) for w in winners), reverse=True)
    return prices[1] if len(prices) > 1 else (prices[0] if prices else 0)


def pick_slot(need, rooms, taken, others_won, avoid_rooms=()):
    """Give every free slot that fits a score, then choose one of the best three at random."""
    hot_hours = {w["start"][-5:] for w in others_won if "start" in w}
    hot_rooms = {w["room_id"] for w in others_won if "room_id" in w}
    options = []
    for room in rooms:
        if not fits(need, room) or room["room_id"] in avoid_rooms:
            continue
        for start in room["free_30min_starts"]:
            if not is_free(room, start, need["minutes"]) or clashes(room, start, need["minutes"], taken):
                continue
            score = len(room["free_30min_starts"])               # a quiet room: more free time
            score -= 10 if start in hot_hours else 0              # someone won at this hour yesterday
            score -= 5 if room["room_id"] in hot_rooms else 0     # someone won in this room yesterday
            score -= 8 if PEAK[0] <= start < PEAK[1] else 0       # the busy morning hours
            score -= 2 if room["capacity"] - need["group_size"] > 6 else 0  # leave big rooms to big groups
            options.append((score, room, start))
    if not options:
        return None
    options.sort(key=lambda o: -o[0])
    _, room, start = _rng.choice(options[:3])
    return room, start


def place(game, need, slot, credits):
    room, start = slot
    result = game.place_bid(room["room_id"], start, add_minutes(start, need["minutes"]), credits)
    return bool(result.get("ok"))


def span(slot, need):
    room, start = slot
    return room["room_id"], start, add_minutes(start, need["minutes"])


def fits(need, room):
    """Is the room good enough for this need?"""
    return room["capacity"] >= need["group_size"] and (room["has_screen"] or not need["screen"])


def is_free(room, start, minutes):
    """Is the room free from `start`, for `minutes`? Every half hour, the last one too."""
    return all(add_minutes(start, passed) in room["free_30min_starts"] for passed in range(0, minutes, 30))


def clashes(room, start, minutes, taken):
    """Would this booking overlap a bid I already placed today for the same room?"""
    end = add_minutes(start, minutes)
    return any(r == room["room_id"] and start < e and s < end for r, s, e in taken)


def add_minutes(start, minutes):
    """add_minutes("10:30", 90) is "12:00"."""
    hour, minute = map(int, start.split(":"))
    total = hour * 60 + minute + minutes
    return f"{total // 60:02d}:{total % 60:02d}"
