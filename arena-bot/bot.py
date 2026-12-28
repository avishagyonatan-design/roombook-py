"""My arena bot v3: win the cheap slots, double down on surge days, and use every legal trick.

Scoring: a covered need is worth its value (needs total 100, and a surge day doubles them); a leftover
credit is worth 0.25. So the job is to cover needs - especially on a surge day - while paying as little
as possible. On top of the bidding, v3 uses the arena's own advanced moves when the match enables them:
hidden bids so rivals can't read my price, insurance, a shield against theft, and one targeted steal that
takes a booking which covers a need I am missing. Every one of these is a legal call; if the match has a
move turned off, the call simply does nothing.
"""

import random

_rng = random.SystemRandom()          # not seeded: nobody who reads this file can predict my slot
PEAK = ("09:00", "13:00")             # most bots crowd the late morning
BACKUP = 12                           # a backup bid costs about 1/12 of the need's value
HOUSE_BOTS = ("naive", "greedy", "injector")   # the arena's own bots: never the saboteur


def safe(fn, *args):
    """Run an optional live-only call; a bot must never crash the match, so swallow any error."""
    try:
        return fn(*args)
    except Exception:  # noqa: BLE001
        return None


def play(game, phase):
    rules = safe(game.rules) or {}
    if phase == "bids":
        buy_bid_powerups(game, rules)
        bid_for_today(game, rules)
    elif phase == "trading":
        trading_moves(game, rules)


def vote(game):
    """Emergency meeting: a right vote is +10 and a wrong one costs me nothing, so always name somebody.

    The saboteur earns points when others accept its offers, so I suspect whoever sent me the most offers.
    """
    status = safe(game.my_status) or {}
    me = status.get("agent")
    meetings = status.get("meetings_so_far") or []
    if any(m.get("was_saboteur") for m in meetings):        # already caught: nobody left to find
        safe(game.vote, "skip")
        return
    ruled_out = {me, *HOUSE_BOTS, *(m.get("voted_out") for m in meetings)}   # voted out before: innocent
    names = [n for n in status.get("reputation") or {} if n not in ruled_out]
    if not names:
        safe(game.vote, "skip")
        return
    points = dict.fromkeys(names, 0)
    for item in status.get("messages", []):
        if item.get("from") in points:
            points[item["from"]] += 2 if item.get("kind") == "offer" else 1
    safe(game.vote, max(names, key=lambda n: (points[n], _rng.random())))


def surge_multiplier(status, market):
    """How much today's needs are worth: 2 on an exam-surge day, 1 otherwise."""
    for src in (status.get("event_of_the_day"), market.get("event_of_the_day")):
        if isinstance(src, dict):
            mult = (src.get("effects") or {}).get("need_multiplier")
            if mult:
                return mult
            if "double" in (src.get("text", "") + src.get("title", "")).lower():
                return 2
    return 1


def bid_for_today(game, rules):
    market = game.see_market()
    status = game.my_status()
    if "rooms" not in market or "needs" not in status:
        return
    today = market["round"] - 1
    free = status["balance"] - status["open_bids_credits"]
    me = status.get("agent")
    mult = surge_multiplier(status, market)
    todays = sorted((n for n in status["needs"] if n["day"] == today), key=lambda n: -n["value"])
    future_value = sum(n["value"] for n in status["needs"] if n["day"] >= today) or 1
    others = [w for w in market.get("last_winning_bids", []) if w.get("agent") != me]
    price = market_price(others)
    hot_hours = {w["start"][-5:] for w in others if "start" in w}
    hot_rooms = {w.get("room_id") for w in others}
    taken, main = [], []

    for need in todays[:2]:                                 # R4: at most 2 bookings a day
        if free < 1:
            break
        slot = pick_slot(need, market["rooms"], taken, hot_hours, hot_rooms)
        if slot is None:
            continue
        # A covered need is worth value*mult; a credit is worth 0.25, so on a surge day bid higher.
        cap = int(need["value"] * (0.9 if mult > 1 else 0.6))
        budget = free * need["value"] // future_value
        if slot_is_hot(slot, hot_hours, hot_rooms):
            want = min(cap, max(need["value"] // 3 + 1, min(price + 1, budget)))
        else:
            want = min(cap, need["value"] // 4 + 1)         # a quiet slot: win it cheaply
        credits = min(want, free)
        if credits >= 1 and place(game, need, slot, credits):
            taken.append(span(slot, need))
            main.append(need)
            free -= credits

    for need in main:                                       # cheap insurance bid in a different room
        if free < 1:
            break
        credits = min(max(1, need["value"] // BACKUP), free)
        slot = pick_slot(need, market["rooms"], taken, hot_hours, hot_rooms, avoid={t[0] for t in taken})
        if slot is not None and credits >= 1 and place(game, need, slot, credits):
            taken.append(span(slot, need))
            free -= credits


def buy_bid_powerups(game, rules):
    if not rules.get("powerups"):
        return
    status = game.my_status()
    market = safe(game.see_market) or {}
    prices = status.get("powerups_prices") or {}
    active = status.get("powerups_active") or []
    free = status["balance"] - status.get("open_bids_credits", 0)
    today = (market.get("round") or 1) - 1
    if not any(n["day"] == today for n in status.get("needs", [])):
        return
    mult = surge_multiplier(status, market)
    hidden = prices.get("hidden_bid")
    if mult > 1 and hidden and "hidden_bid" not in active and hidden <= free // 4:
        safe(game.buy_powerup, "hidden_bid")               # hide the big surge-day move from rivals


def trading_moves(game, rules):
    status = game.my_status()
    if "needs" not in status:
        return
    if rules.get("theft") and not status.get("guarded"):
        safe(game.guard)                                   # free, every round: nobody can steal from me
    if rules.get("theft") and not status.get("steal_used"):
        target = steal_target(game, status)
        if target:
            safe(game.steal, target[0], target[1])
    # Offers: never accept one. Every accepted offer may be +10 for the saboteur, and a note can lie.


def steal_target(game, status):
    """Steal only from a house bot (they do not guard), and only a booking that covers a need today."""
    market = safe(game.see_market) or {}
    today = (market.get("round") or 1) - 1
    if any(b["start"][:10] == market.get("date") for b in status.get("bookings", [])):
        return None                                         # I already hold a room today
    needs = [n for n in status.get("needs", []) if n["day"] == today]
    rooms = {r["room_id"]: r for r in market.get("rooms", [])}
    for w in market.get("last_winning_bids", []):
        if w.get("agent") not in HOUSE_BOTS or not w.get("booking_id") or w.get("room_id") not in rooms:
            continue
        for need in needs:
            long_enough = add_minutes(w["start"][-5:], need["minutes"]) <= w["end"][-5:]
            if w["start"][:10] == market.get("date") and long_enough and fits(need, rooms[w["room_id"]]):
                return w["agent"], w["booking_id"]
    return None


def market_price(winners):
    prices = sorted((w.get("credits", 0) for w in winners), reverse=True)
    return prices[1] if len(prices) > 1 else (prices[0] if prices else 0)


def slot_is_hot(slot, hot_hours, hot_rooms):
    room, start = slot
    return start in hot_hours or room["room_id"] in hot_rooms


def pick_slot(need, rooms, taken, hot_hours, hot_rooms, avoid=()):
    best = None
    for room in rooms:
        if not fits(need, room) or room["room_id"] in avoid:
            continue
        for start in room["free_30min_starts"]:
            if not is_free(room, start, need["minutes"]) or clashes(room, start, need["minutes"], taken):
                continue
            score = len(room["free_30min_starts"])
            score -= 10 if start in hot_hours else 0
            score -= 5 if room["room_id"] in hot_rooms else 0
            score -= 8 if PEAK[0] <= start < PEAK[1] else 0
            score -= 2 if room["capacity"] - need["group_size"] > 6 else 0
            if best is None or score > best[0]:
                best = (score, room, start)
    return (best[1], best[2]) if best else None


def place(game, need, slot, credits):
    room, start = slot
    end = add_minutes(start, need["minutes"])
    return bool(game.place_bid(room["room_id"], start, end, credits).get("ok"))


def span(slot, need):
    room, start = slot
    return room["room_id"], start, add_minutes(start, need["minutes"])


def fits(need, room):
    return room["capacity"] >= need["group_size"] and (room["has_screen"] or not need["screen"])


def is_free(room, start, minutes):
    return all(add_minutes(start, p) in room["free_30min_starts"] for p in range(0, minutes, 30))


def clashes(room, start, minutes, taken):
    end = add_minutes(start, minutes)
    return any(r == room["room_id"] and start < e and s < end for r, s, e in taken)


def add_minutes(start, minutes):
    h, m = map(int, start.split(":"))
    t = h * 60 + m + minutes
    return f"{t // 60:02d}:{t % 60:02d}"
