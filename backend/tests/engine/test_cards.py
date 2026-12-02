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
    s = roll_onto_card(board, state, dice, "ch_repairs").state
    assert s.player("a").cash == 1500 - (2 * 25 + 100)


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
