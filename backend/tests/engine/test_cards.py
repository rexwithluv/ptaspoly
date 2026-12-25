from ptaspoly_engine import Action, ActionType, Phase, apply_action


def roll_onto_card(board, state, dice, card_id, deck="chance", start=0, roll=(3, 4)):
    """Place card_id on top of its deck and land on a deck square."""
    order = state.decks[deck].order
    order.remove(card_id)
    order.insert(state.decks[deck].position, card_id)
    state.players[0].position = start
    dice.push(roll)
    return apply_action(board, state, Action(type=ActionType.ROLL, player="a"), dice)


def test_move_to_go_card(board, game):
    state, dice = game()
    r = roll_onto_card(board, state, dice, "ch_go")  # 0+7 -> ch1 (7)
    s = r.state
    assert s.player("a").position == 0
    assert s.player("a").cash == 1700


def test_get_out_card_is_held_and_used(board, game):
    state, dice = game()
    s = roll_onto_card(board, state, dice, "ch_out").state
    assert s.player("a").jail_cards == ["ch_out"]
    s.phase = Phase.IN_JAIL
    s.players[0].in_jail = True
    s = apply_action(board, s, Action(type=ActionType.USE_JAIL_CARD, player="a"), dice).state
    assert not s.player("a").in_jail and s.player("a").jail_cards == []


def test_held_card_is_skipped_when_drawing(board, game):
    state, dice = game()
    state.players[1].jail_cards = ["ch_out"]
    s = roll_onto_card(board, state, dice, "ch_out").state
    assert s.player("a").jail_cards == []


def test_pay_each_and_collect_each(board, game):
    state, dice = game()
    s = roll_onto_card(board, state, dice, "ch_round").state
    assert s.player("a").cash == 1400
    assert s.player("b").cash == 1550 and s.player("c").cash == 1550

    state, dice = game()
    s = roll_onto_card(board, state, dice, "cm_birthday", deck="community", roll=(1, 1)).state
    assert s.player("a").cash == 1540


def test_repairs_card(board, game):
    state, dice = game()
    state.properties["s01"].owner = "a"
    state.properties["s02"].owner = "a"
    state.properties["s01"].level = 2
    state.properties["s02"].level = 5
    r = roll_onto_card(board, state, dice, "ch_repairs")
    assert r.state.player("a").cash == 1500 - (2 * 25 + 100)
    bill = next(ev for ev in r.events if ev.kind == "repairs")
    assert bill.player == "a"
    assert bill.data == {"houses": 2, "hotels": 1, "per_house": 25, "per_hotel": 100, "amount": 150}
    assert any(ev.kind == "paid" and ev.data["reason"] == "repairs" for ev in r.events)


def test_repairs_card_with_nothing_built_says_so(board, game):
    """Nothing to pay is still said out loud (#160): a bill of 0, and no payment."""
    state, dice = game()
    state.properties["s01"].owner = "a"  # owned, but nothing built on it
    r = roll_onto_card(board, state, dice, "ch_repairs")
    assert r.state.player("a").cash == 1500
    bill = next(ev for ev in r.events if ev.kind == "repairs")
    assert bill.data["amount"] == 0 and bill.data["houses"] == 0 and bill.data["hotels"] == 0
    assert not any(ev.kind == "paid" for ev in r.events)


def test_nearest_transit_double_rent(board, game):
    state, dice = game()
    state.properties["t02"].owner = "b"  # index 15, next after 7
    s = roll_onto_card(board, state, dice, "ch_transit").state
    assert s.player("a").position == 15
    assert s.player("a").cash == 1500 - 50


def test_move_back_three_can_chain(board, game):
    state, dice = game()
    s = roll_onto_card(board, state, dice, "ch_back3").state  # 7 -> 4 tax 200
    assert s.player("a").position == 4
    assert s.player("a").cash == 1300


def test_cruising_card(board, game):
    state, dice = game()
    s = roll_onto_card(board, state, dice, "ch_cruising").state
    assert s.player("a").in_jail and s.phase == Phase.MANAGE


def test_the_second_phrase_of_a_card_is_optional():
    from ptaspoly_engine import load_board
    from ptaspoly_engine.board import Board

    from .conftest import CONFIG_DIR

    boyberry = load_board(CONFIG_DIR, "boyberry")
    cards = [c for d in boyberry.decks.values() for c in d.cards]
    assert len(cards) == 28
    assert all(c.alt and set(c.alt) == {"es", "gl"} and c.alt != c.text for c in cards)
    # games saved before it existed load the same
    saved = load_board(CONFIG_DIR, "default").model_dump(mode="json")
    for deck in saved["decks"].values():
        for card in deck["cards"]:
            assert card.pop("alt") is None
    assert Board.model_validate(saved) == load_board(CONFIG_DIR, "default")


def test_boyberry_plays_like_the_default_board():
    """Its own places and words, with the same money: prices, rents and what the cards do."""
    from ptaspoly_engine import load_board

    from .conftest import CONFIG_DIR

    a, b = load_board(CONFIG_DIR, "default"), load_board(CONFIG_DIR, "boyberry")
    for x, y in zip(a.squares, b.squares, strict=True):
        assert (x.type, x.group, x.price, x.rents, x.amount, x.multipliers) == (y.type, y.group, y.price, y.rents, y.amount, y.multipliers)
    for deck in ("chance", "community"):
        kinds = [sorted(c.effect.type for c in z.decks[deck].cards) for z in (a, b)]
        assert kinds[0] == kinds[1], deck
