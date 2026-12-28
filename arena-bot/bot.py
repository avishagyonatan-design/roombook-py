"""My arena bot v4: go where nobody bids, and pay almost nothing.

A covered need is worth its value (100 in total) and a leftover credit is worth 0.25. In a quiet slot even
1 or 2 credits win, so the choice of the slot matters more than the price. For every need of today the bot
places one main bid and three 1-credit backups in other rooms, late in the day and away from the rooms and
hours where the others won before. In the trading phase it guards its rooms, may steal one room from a
house bot, and never accepts an offer. In a meeting it votes for whoever sent it the most offers.
"""

import random

_rng = random.SystemRandom()          # not seeded: nobody who reads this file can predict my slot
PEAK = ("09:00", "13:00")             # most bots crowd the late morning
BIDS = 4                              # bids per need: one main bid and three backups in other rooms
MAIN = 0.07                           # the main bid, as a part of the need's value
BACK = 0.01                           # a backup bid: always 1 credit
SHORT = 1.3                           # Friday closes early, so everybody fights for the same hours
LATE = 0.5                            # points for every hour later in the day
ROOM_HEAT, HOUR_HEAT = 6.0, 1.0       # how much to avoid rooms and hours where the others won
PEAK_COST = 6.0                       # how much to avoid the late morning
FREE = 0.1                            # a small bonus for a room with a lot of free time
NOISE = 4.0                           # randomness, so nobody can predict my slot
_seen = set()                         # where the others won so far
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
        bid_for_today(game)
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


def bid_for_today(game):
    market = game.see_market()
    status = game.my_status()
    if "rooms" not in market or "needs" not in status:
        return
    today = market["round"] - 1
    remember(market, status.get("agent"))
    free = status["balance"] - status["open_bids_credits"]
    mult = surge_multiplier(status, market)
    todays = sorted((n for n in status["needs"] if n["day"] == today), key=lambda n: -n["value"])[:2]
    later = sum(n["value"] for n in status["needs"] if n["day"] > today)
    now = sum(n["value"] for n in todays) * mult
    spend = free if later == 0 else int(free * now / (now + later))
    short_day = not any(s >= "15:00" for r in market["rooms"] for s in r["free_30min_starts"])
    taken = []
    for step in range(BIDS):                                # first one main bid per need, then backups
        for need in todays:
            slot = pick_slot(need, market["rooms"], taken, avoid={t[0] for t in taken})
            slot = slot or pick_slot(need, market["rooms"], taken)
            if slot is None:
                continue
            part = (MAIN if step == 0 else BACK) * (SHORT if short_day else 1) * (1.5 if mult > 1 else 1)
            credits = min(max(1, round(need["value"] * part)), spend, free)
            if credits >= 1 and place(game, need, slot, credits):
                taken.append(span(slot, need))
                free -= credits
                spend -= credits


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


def remember(market, me):
    """Keep where the others won, for the whole match: (room, start, end) of every published win."""
    if market["round"] == 1:
        _seen.clear()
    for w in market.get("last_winning_bids", []):
        if w.get("agent") != me and "room_id" in w:
            _seen.add((w["room_id"], w["start"][:10], w["start"][-5:], w["end"][-5:]))


def crowd(room_id, start, end):
    """How often the others won at these hours: in this room (counts more) and in any room."""
    hits = [r for r, _, s, e in _seen if s < end and start < e]
    return ROOM_HEAT * hits.count(room_id) + HOUR_HEAT * len(hits)


def pick_slot(need, rooms, taken, avoid=()):
    """The quietest slot that fits: late in the day, where the others did not win before."""
    options = []
    for room in rooms:
        if not fits(need, room) or room["room_id"] in avoid:
            continue
        for start in room["free_30min_starts"]:
            if not is_free(room, start, need["minutes"]) or clashes(room, start, need["minutes"], taken):
                continue
            end = add_minutes(start, need["minutes"])
            hour = int(start[:2]) + int(start[3:]) / 60
            score = LATE * hour - crowd(room["room_id"], start, end)
            score -= PEAK_COST if start < PEAK[1] and end > PEAK[0] else 0
            score += FREE * len(room["free_30min_starts"])
            options.append((score + NOISE * _rng.random(), room, start))
    if not options:
        return None
    _, room, start = max(options, key=lambda o: o[0])
    return room, start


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
