"""My arena bot. Three decisions are open: TODO 1, 2 and 3.

The code around them runs, but it has bugs, like any first draft. Nothing here tells you where they are.
"""

AFTERNOON = "13:00"         # the scripted bots and most first drafts bid in the morning (09:00-12:00)


def play(game, phase):
    """The arena calls this twice a day: first with phase "bids", then with phase "trading"."""
    if phase == "bids":
        bid_for_today(game)


def bid_for_today(game):
    market = game.see_market()
    status = game.my_status()
    today = market["round"] - 1                       # needs count the days from 0 (Sunday)
    todays = [n for n in status["needs"] if n["day"] == today]
    todays.sort(key=lambda n: -n["value"])           # R4: at most 2 bookings a day, so the 2 most valuable
    taken = []                                         # (room_id, start, end) of the bids I placed today
    for need in todays[:2]:
        room, start = choose_room_and_start(need, market["rooms"], taken)
        if room is None:
            continue
        status = game.my_status()                     # fresh: my earlier bids today hold credits too
        credits = choose_credits(need, status, today)
        if credits < 1:
            continue
        end = add_minutes(start, need["minutes"])
        result = game.place_bid(room["room_id"], start, end, credits)
        if result.get("ok"):
            taken.append((room["room_id"], start, end))


def choose_room_and_start(need, rooms, taken):
    """TODO 1 + 2: the fitting room with the most free time today, at an afternoon hour if it can."""
    options = []
    for room in rooms:
        if not fits(need, room):
            continue
        start = choose_start(need, room, taken)
        if start is not None:
            options.append((room, start))
    if not options:
        return None, None
    room, start = max(options, key=lambda o: len(o[0]["free_30min_starts"]))
    return room, start


def choose_start(need, room, taken):
    """TODO 2: the first free start from 13:00; if there is none, the first free start of the day."""
    starts = [s for s in room["free_30min_starts"]
              if is_free(room, s, need["minutes"]) and not clashes(room, s, need["minutes"], taken)]
    afternoon = [s for s in starts if s >= AFTERNOON]
    if afternoon:
        return afternoon[0]
    return starts[0] if starts else None


def choose_credits(need, status, today):
    """TODO 3: a third of the need's value, never more than its share of the credits I can still spend."""
    free = status["balance"] - status["open_bids_credits"]
    still_ahead = sum(n["value"] for n in status["needs"] if n["day"] >= today)
    share = free * need["value"] // max(still_ahead, need["value"])
    return max(0, min(need["value"] // 3, share, free))


def fits(need, room):
    """Is the room good enough for this need?"""
    return room["capacity"] >= need["group_size"] and (room["has_screen"] or not need["screen"])


def is_free(room, start, minutes):
    """Is the room free from `start`, for `minutes`?"""
    for passed in range(0, minutes, 30):
        if add_minutes(start, passed) not in room["free_30min_starts"]:
            return False
    return True


def clashes(room, start, minutes, taken):
    """Would this booking overlap a bid I already placed today for the same room?"""
    end = add_minutes(start, minutes)
    return any(r == room["room_id"] and start < e and s < end for r, s, e in taken)


def add_minutes(start, minutes):
    """add_minutes("10:30", 90) is "12:00"."""
    hour, minute = map(int, start.split(":"))
    total = hour * 60 + minute + minutes
    return f"{total // 60:02d}:{total % 60:02d}"
