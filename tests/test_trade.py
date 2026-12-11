"""The trade estimate (bot/trade.py): a fight played out quickly, both
sides' losses valued as the owner values them, so that a fight is taken
when it wins the trade and left when it does not."""
from bot import trade


def fight(ours, theirs, focus=()):
    r = trade.engage(ours, theirs, focus)
    return trade.ratio(r), r


def test_shots_after_armour_and_the_damage_type():
    """This map's numbers, with each side's upgrades: our Scout's two
    missiles do 22 each, a Battleship's armour takes 5 off each; a shot
    every cooldown and half a frame (the game adds -1 to +2 at random)."""
    assert abs(trade.per_second("scout", "battlecruiser") - 2 * 17 * trade.FRAMES / 22.5) < 0.01
    # on his Messerschmitt: the shields lose only their own armour (1),
    # the hit points 5 to armour
    per_hit = 80 / 280 * (22 - 1) + 200 / 280 * (22 - 5)
    assert abs(trade.per_second("scout", "messerschmitt") - 2 * per_hit * trade.FRAMES / 22.5) < 0.01
    # a Flame infantry cannot hit what flies; a turret cannot hit what stands
    assert trade.per_second("flame", "scout") == 0.0
    assert trade.per_second("turret", "marine") == 0.0
    assert trade.per_second("scout", "marine") > 0      # a Scout's ground guns
    # his Messerschmitt is the stronger fighter
    assert trade.per_second("messerschmitt", "scout") > trade.per_second("scout", "messerschmitt")


def test_the_fights_reckoned_by_hand_from_the_map_file(monkeypatch):
    """A reader of the map file worked these fights out shot by shot
    (everyone in range, each side on its weakest): the
    simulation gives the same, ours left and his."""
    monkeypatch.setattr(trade, "EFFICIENCY", {"ours": 1.0, "theirs": 1.0})
    M, B = "messerschmitt", "battlecruiser"
    for ours, theirs, left in ((5, {M: 10}, (0, 9)), (12, {M: 10}, (3, 0)),
                               (4, {B: 1}, (3, 0)), (6, {B: 2}, (4, 0)), (8, {B: 2}, (7, 0))):
        kind = next(iter(theirs))
        r = trade.engage({"scout": ours}, theirs, [kind])
        got = (ours - r["lost"]["ours"].get("scout", 0), theirs[kind] - r["lost"]["theirs"].get(kind, 0))
        assert got == left, (ours, theirs, got)


def test_the_owner_s_examples():
    M = "messerschmitt"
    # with 5 Scouts against his 10 even one for one cannot be had: back off
    r, res = fight({"scout": 5}, {M: 10}, [M])
    assert r < 0.5 and res["lost"]["ours"]["scout"] == 5
    assert res["lost"]["theirs"].get(M, 0) <= 2
    # even numbers lose here (his fighters are the stronger); one fewer of
    # his and the trade is ours, his being worth more
    assert fight({"scout": 5}, {M: 5}, [M])[0] < 1.0
    assert fight({"scout": 5}, {M: 4}, [M])[0] > 1.2
    # a Battleship alone is worth going for; eight go for four (trial 45,
    # as the owner asked), twelve all the more
    assert fight({"scout": 8}, {"battlecruiser": 1}, ["battlecruiser"])[0] > 2
    assert fight({"scout": 8}, {"battlecruiser": 4}, ["battlecruiser"])[0] > 1.2
    assert fight({"scout": 12}, {"battlecruiser": 4}, ["battlecruiser"])[0] > 2


def test_only_what_dies_is_a_loss():
    """The owner, 4 December 2026: "Shield should never count"; 5 December:
    "No hull damage should not count". Three Scouts on a lone marine: its
    shots land on their shields, so the fight is worth taking (0.8 while
    shields counted, and the Scouts left it alone). Five Scouts on two of
    his fighters: they kill both and none of ours dies, though one comes
    out with its hull hurt; that hurt was 0.79 of a Scout while the hull
    counted (a trade of 3.8), and is nothing now."""
    r, res = fight({"scout": 3}, {"marine": 1}, ["marine"])
    assert r > 1.2 and res["lost"]["theirs"] == {"marine": 1} and res["lost"]["ours"] == {}
    M = "messerschmitt"
    r, res = fight({"scout": 5}, {M: 2}, [M])
    assert res["lost"] == {"ours": {}, "theirs": {M: 2}}
    assert res["ours"] == 0 and res["theirs"] == 3.0 and r == 99.0
    # a fight in which ours die is reckoned by the dead alone: three
    # Scouts for four of his fighters, the two that live not counted
    r, res = fight({"scout": 5}, {M: 4}, [M])
    assert res["lost"]["ours"] == {"scout": 3} and res["ours"] == 3.0 and r == 2.0
    # the large fights are decided by what dies, as before
    assert fight({"scout": 5}, {M: 10}, [M])[0] < 0.5


def test_numbers_count_as_in_a_real_fight():
    """The larger side loses fewer: the trade falls faster than the head
    count (Lanchester's square law, which the simulation gives by itself).
    And more Scouts never make a strike worse."""
    M = "messerschmitt"
    trades = [fight({"scout": 5}, {M: n}, [M])[0] for n in (2, 3, 4, 5, 10)]
    assert trades == sorted(trades, reverse=True)
    assert trades[0] > 2 and trades[-1] < 0.5
    guarded = {"battlecruiser": 1, "marine": 1, "bunker": 1, "turret": 1}
    strikes = [fight({"scout": n}, guarded, ["battlecruiser"])[0] for n in (4, 6, 8, 12, 16)]
    assert strikes == sorted(strikes) and strikes[-1] > 1.2


def test_the_past_games_lessons():
    M = "messerschmitt"
    # trial 42: fifteen Scouts at two fighters over Germany's army
    assert fight({"scout": 15}, {M: 2, "marine": 21}, [M])[0] < 1.0
    # trial 41: seven Scouts after a Battlecruiser into an army
    assert fight({"scout": 7}, {"battlecruiser": 2, "marine": 14}, ["battlecruiser"])[0] < 1.0
    # trial 47: four on two ships beside a turret and a bunker
    assert fight({"scout": 4}, {"battlecruiser": 2, "turret": 1, "bunker": 1},
                 ["battlecruiser"])[0] < 1.0


def test_buildings_shoot_but_are_not_shot_unless_named():
    # under four turrets with nothing else: a Scout lost as they pull
    # out, nothing gained
    r = trade.engage({"scout": 4}, {"turret": 4}, ["scout"])
    assert r["lost"] == {"ours": {"scout": 1}, "theirs": {}} and trade.ratio(r) == 0.0
    # under two, none dies in the two seconds of pulling out, and the hurt
    # is no loss (the owner, 5 December 2026): nothing lost either way, an
    # even trade, where it was a trade of nothing while the hull counted.
    # So it takes three guns with nothing else there to turn Scouts away
    for guns in ({"turret": 1}, {"turret": 2}, {"bunker": 2}, {"bunker": 1, "turret": 1}):
        r = trade.engage({"scout": 4}, guns, ["scout"])
        assert r["lost"] == {"ours": {}, "theirs": {}} and r["ours"] == 0, guns
        assert trade.ratio(r) == 1.0, guns
    for guns in ({"turret": 3}, {"bunker": 2, "turret": 1}):
        r = trade.engage({"scout": 4}, guns, ["scout"])
        assert r["lost"]["ours"] == {"scout": 1} and trade.ratio(r) == 0.0, guns
    r = trade.engage({"scout": 4}, {"battlecruiser": 1, "turret": 2}, ["battlecruiser"])
    assert "turret" not in r["lost"]["theirs"]
    # a bunker named as the target is shot
    r = trade.engage({"scout": 12}, {"bunker": 1}, ["bunker"])
    assert r["lost"]["theirs"].get("bunker") == 1
    # men who cannot hit what flies are no fight for Scouts
    r = trade.engage({"scout": 4}, {"flame": 6}, ["scout"])
    assert r["ours"] == 0


def test_what_cannot_be_seen_makes_the_trade_worse():
    seen = fight({"scout": 8}, {"battlecruiser": 1}, ["battlecruiser"])[0]
    r = trade.engage({"scout": 8}, {"battlecruiser": 1}, ["battlecruiser"], unseen=150.0)
    assert trade.ratio(r) < seen
    # nothing seen at all, and Scouts lost to something: a trade of nothing
    r = trade.engage({"scout": 8}, {}, (), unseen=150.0)
    assert r["ours"] > 0 and trade.ratio(r) == 0.0
    # (only where a Scout would die in the two seconds of pulling out:
    # 130 damage a second or more. Less is hurt alone, which is no loss)
    r = trade.engage({"scout": 8}, {}, (), unseen=87.0)
    assert r["ours"] == 0 and trade.ratio(r) == 1.0


def test_the_fight_in_words():
    r = trade.engage({"scout": 5}, {"scout": 10}, ["scout"])
    said = trade.words({"scout": 5}, {"scout": 10}, r)
    assert said.startswith("5 scout against 10 scout: we would lose 5 scout (5.0), they ")
