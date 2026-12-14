"""
Automated tests for the Klondike Solitaire project (Phase 10).

Run from the project folder with:
    python -m unittest discover -v
"""

import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from card import Card, SUITS                      # noqa: E402
from deck import Deck                             # noqa: E402
from stack import Stack                           # noqa: E402
from fifo_queue import Queue                      # noqa: E402
from linked_list import LinkedList                # noqa: E402
from game_logic import KlondikeGame, MoveError    # noqa: E402
from hint_system import HintSystem                # noqa: E402


def make_game(tableau=None, foundations=None, waste=None, stock=None, draw_count=1):
    """
    Build a game with a hand-made layout.  Cards are given as ids ("H7", "S13").
    tableau: list of 7 (hidden_ids, visible_ids) pairs (missing columns are empty)
    Every card not mentioned is put in the stock so there are always 52 cards.
    """
    game = KlondikeGame(draw_count=draw_count, seed=1)
    tableau = list(tableau or [])
    while len(tableau) < 7:
        tableau.append(([], []))
    foundations = list(foundations or [])
    while len(foundations) < 4:
        foundations.append([])
    waste = list(waste or [])
    used = set(waste)
    for f in foundations:
        used.update(f)
    for hidden, visible in tableau:
        used.update(hidden)
        used.update(visible)
    rest = [i for i in game.state.cards_by_id if i not in used]
    if stock is not None:
        stock = list(stock)
        rest = stock + [i for i in rest if i not in stock]
    game.state.restore({
        "stock": rest, "waste": waste, "foundations": foundations,
        "tableau": [{"hidden": h, "visible": v} for h, v in tableau],
        "score": 0, "moves": 0,
    })
    game.history.reset()
    assert game.state.is_consistent(), game.state.integrity_problems()
    return game


def tab(index, card_id):
    return {"pile": "tableau", "index": index, "card_id": card_id}


def col(index):
    return {"pile": "tableau", "index": index}


FOUNDATION = {"pile": "foundation"}


class TestCardAndDeck(unittest.TestCase):
    def test_52_unique_cards(self):
        deck = Deck()
        self.assertEqual(deck.size(), 52)
        self.assertEqual(len(set(deck.order())), 52)
        for suit in SUITS:
            self.assertEqual(sorted(c.rank for c in deck.cards if c.suit == suit), list(range(1, 14)))

    def test_card_colors_and_ids(self):
        self.assertEqual(Card("hearts", 1).id, "H1")
        self.assertEqual(Card.from_id("S13").suit, "spades")
        self.assertEqual(Card("diamonds", 5).color, "red")
        self.assertEqual(Card("clubs", 5).color, "black")
        with self.assertRaises(ValueError):
            Card("hearts", 14)

    def test_shuffle_changes_order_but_keeps_cards(self):
        deck = Deck()
        original = deck.order()
        deck.shuffle(random.Random(5))
        self.assertNotEqual(deck.order(), original)
        self.assertEqual(sorted(deck.order()), sorted(original))

    def test_same_seed_same_shuffle(self):
        a, b = Deck(), Deck()
        a.shuffle(random.Random(42))
        b.shuffle(random.Random(42))
        self.assertEqual(a.order(), b.order())

    def test_face_down_card_hides_identity(self):
        self.assertEqual(Card("hearts", 5, face_up=False).to_dict(), {"face_up": False})


class TestDataStructures(unittest.TestCase):
    def test_stack_is_lifo(self):
        s = Stack()
        self.assertTrue(s.is_empty())
        for i in (1, 2, 3):
            s.push(i)
        self.assertEqual((s.peek(), s.size()), (3, 3))
        self.assertEqual([s.pop(), s.pop(), s.pop()], [3, 2, 1])
        self.assertTrue(s.is_empty())
        with self.assertRaises(IndexError):
            s.pop()
        self.assertIsNone(s.peek())

    def test_queue_is_fifo(self):
        q = Queue()
        for i in range(5):
            q.enqueue(i)
        self.assertEqual((q.peek(), q.size()), (0, 5))
        self.assertEqual([q.dequeue() for _ in range(5)], [0, 1, 2, 3, 4])
        self.assertTrue(q.is_empty())
        with self.assertRaises(IndexError):
            q.dequeue()

    def test_queue_stays_correct_over_many_operations(self):
        q, expected = Queue(), []
        rng = random.Random(3)
        for n in range(2000):
            if expected and rng.random() < 0.45:
                self.assertEqual(q.dequeue(), expected.pop(0))
            else:
                q.enqueue(n)
                expected.append(n)
            self.assertEqual(q.size(), len(expected))
        self.assertEqual(q.to_list(), expected)

    def test_linked_list_operations(self):
        ll = LinkedList()
        for x in (1, 2, 3):
            ll.insert(x)
        ll.insert(0, 0)           # at the front
        ll.insert(99, 2)          # in the middle
        self.assertEqual(ll.traverse(), [0, 1, 99, 2, 3])
        self.assertIsNotNone(ll.search(99))
        self.assertIsNone(ll.search(1234))
        self.assertEqual(ll.delete(99), 99)
        self.assertIsNone(ll.delete(99))
        self.assertEqual(ll.traverse(), [0, 1, 2, 3])
        self.assertEqual(ll.delete(3), 3)                 # delete the tail
        self.assertEqual(ll.last(), 2)
        ll.insert(7)                                      # tail pointer must still work
        self.assertEqual(ll.traverse(), [0, 1, 2, 7])
        self.assertEqual(ll.delete(0), 0)                 # delete the head
        self.assertEqual(ll.first(), 1)
        self.assertEqual(ll.size(), 3)

    def test_linked_list_detach(self):
        ll = LinkedList()
        ll.extend([1, 2, 3, 4])
        self.assertEqual(ll.get_from(3), [3, 4])
        self.assertEqual(ll.traverse(), [1, 2, 3, 4])
        self.assertEqual(ll.detach_from(3), [3, 4])
        self.assertEqual(ll.traverse(), [1, 2])
        ll.insert(5)
        self.assertEqual(ll.traverse(), [1, 2, 5])
        self.assertEqual(ll.detach_from(1), [1, 2, 5])
        self.assertTrue(ll.is_empty())
        self.assertEqual(ll.detach_from(1), [])


class TestDealing(unittest.TestCase):
    def setUp(self):
        self.game = KlondikeGame(seed=11)
        self.state = self.game.state

    def test_seven_columns_with_increasing_sizes(self):
        self.assertEqual([p.size() for p in self.state.tableau], [1, 2, 3, 4, 5, 6, 7])

    def test_only_last_card_of_each_column_is_face_up(self):
        for i, pile in enumerate(self.state.tableau):
            self.assertEqual(pile.visible.size(), 1)
            self.assertEqual(pile.hidden.size(), i)
            self.assertTrue(pile.top_card().face_up)
            self.assertTrue(all(not c.face_up for c in pile.hidden.to_list()))

    def test_stock_has_24_face_down_cards_and_other_piles_are_empty(self):
        self.assertEqual(self.state.stock.size(), 24)
        self.assertTrue(all(not c.face_up for c in self.state.stock.to_list()))
        self.assertTrue(self.state.waste.is_empty())
        self.assertTrue(all(f.is_empty() for f in self.state.foundations))

    def test_no_missing_or_duplicate_cards(self):
        self.assertEqual(self.state.integrity_problems(), [])
        self.assertEqual(len(self.state.card_index), 52)

    def test_dictionary_index_matches_piles(self):
        for pile in self.state.tableau:
            for pos, card in enumerate(pile.all_cards()):
                info = self.state.locate(card.id)
                self.assertEqual(info["pile"], "tableau")
                self.assertEqual(info["index"], pile.index)
                self.assertEqual(info["position"], pos)
                self.assertEqual(info["face_up"], card.face_up)
        self.assertEqual(self.state.locate(self.state.stock.peek().id)["pile"], "stock")


class TestTableauRules(unittest.TestCase):
    def test_valid_move_alternating_color_descending(self):
        g = make_game(tableau=[([], ["H6"]), ([], ["S7"])])
        self.assertTrue(g.can_move(tab(0, "H6"), col(1)))
        g.move(tab(0, "H6"), col(1))
        self.assertEqual([c.id for c in g.state.tableau[1].visible.traverse()], ["S7", "H6"])
        self.assertTrue(g.state.tableau[0].is_empty())

    def test_same_color_rejected(self):
        g = make_game(tableau=[([], ["H6"]), ([], ["D7"])])
        with self.assertRaises(MoveError):
            g.move(tab(0, "H6"), col(1))

    def test_wrong_rank_rejected(self):
        g = make_game(tableau=[([], ["H5"]), ([], ["S7"])])
        with self.assertRaises(MoveError):
            g.move(tab(0, "H5"), col(1))

    def test_only_king_on_empty_column(self):
        g = make_game(tableau=[([], ["H12"]), ([], ["S13"]), ([], [])])
        with self.assertRaises(MoveError):
            g.move(tab(0, "H12"), col(2))
        g.move(tab(1, "S13"), col(2))
        self.assertEqual(g.state.tableau[2].top_card().id, "S13")

    def test_move_sequence_of_cards_together(self):
        g = make_game(tableau=[([], ["S8", "H7", "C6"]), ([], ["D9"])])
        g.move(tab(0, "S8"), col(1))
        self.assertEqual([c.id for c in g.state.tableau[1].visible.traverse()],
                         ["D9", "S8", "H7", "C6"])
        self.assertTrue(g.state.tableau[0].is_empty())

    def test_move_part_of_a_sequence(self):
        g = make_game(tableau=[([], ["S8", "H7", "C6"]), ([], ["C8"])])
        g.move(tab(0, "H7"), col(1))
        self.assertEqual([c.id for c in g.state.tableau[0].visible.traverse()], ["S8"])
        self.assertEqual([c.id for c in g.state.tableau[1].visible.traverse()], ["C8", "H7", "C6"])

    def test_cannot_move_face_down_or_missing_card(self):
        g = make_game(tableau=[(["H5"], ["S9"]), ([], ["D10"])])
        for bad in (tab(0, "H5"), tab(0, "C2"), tab(0, "XX"), tab(1, "S9")):
            with self.assertRaises(MoveError):
                g.move(bad, col(1))
        self.assertEqual(g.state.moves, 0)

    def test_move_onto_same_column_rejected(self):
        g = make_game(tableau=[([], ["S8", "H7"])])
        with self.assertRaises(MoveError):
            g.move(tab(0, "H7"), col(0))

    def test_malformed_requests_never_crash(self):
        g = make_game(tableau=[([], ["H6"]), ([], ["S7"])])
        junk = [None, 5, "x", [], {}, {"pile": "nope"}, {"pile": "tableau"},
                {"pile": "tableau", "index": 99}, {"pile": "tableau", "index": True},
                {"pile": "tableau", "index": "1"}, {"pile": "foundation", "index": -1}]
        for source in junk:
            for target in junk + [col(1)]:
                with self.assertRaises(MoveError):
                    g.move(source, target)
        self.assertTrue(g.state.is_consistent())
        self.assertEqual(g.state.moves, 0)


class TestFlippingAndScore(unittest.TestCase):
    def test_automatic_flip_after_move(self):
        g = make_game(tableau=[(["C4", "D9"], ["H6"]), ([], ["S7"])])
        msg = g.move(tab(0, "H6"), col(1))
        pile = g.state.tableau[0]
        self.assertEqual(pile.top_card().id, "D9")
        self.assertTrue(pile.top_card().face_up)
        self.assertEqual(pile.hidden.size(), 1)
        self.assertIn("Turned over", msg)
        self.assertTrue(g.state.locate("D9")["face_up"])
        self.assertEqual(g.state.score, 5)          # +5 for the flip

    def test_scoring_rules(self):
        g = make_game(tableau=[([], ["H1"]), ([], ["S7"])], waste=["D6"])
        g.move(tab(0, "H1"), FOUNDATION)
        self.assertEqual(g.state.score, 10)            # tableau -> foundation: +10
        g.move({"pile": "waste"}, col(1))
        self.assertEqual(g.state.score, 15)            # waste -> tableau: +5

    def test_score_never_negative_and_foundation_back_to_tableau(self):
        g = make_game(tableau=[([], ["S2"])], foundations=[["D1"]])
        # A red Ace may go on a black 2 only if the foundation card is the Ace of
        # hearts/diamonds -- here D1 on S2 IS legal (red 1 on black 2).
        self.assertTrue(g.can_move({"pile": "foundation", "index": 0}, col(0)))
        g = make_game(tableau=[([], ["S2"])], foundations=[["H1"]])
        g.move({"pile": "foundation", "index": 0}, col(0))
        self.assertEqual(g.state.score, 0)               # -15 but clamped at 0
        self.assertEqual(g.state.tableau[0].top_card().id, "H1")
        self.assertTrue(g.state.foundations[0].is_empty())


class TestFoundation(unittest.TestCase):
    def test_must_start_with_ace(self):
        g = make_game(tableau=[([], ["H2"])])
        with self.assertRaises(MoveError):
            g.move(tab(0, "H2"), FOUNDATION)

    def test_build_up_in_order_and_same_suit(self):
        g = make_game(tableau=[([], ["H1"]), ([], ["H2"]), ([], ["S3"]), ([], ["H3"])])
        g.move(tab(0, "H1"), FOUNDATION)
        with self.assertRaises(MoveError):
            g.move(tab(2, "S3"), FOUNDATION)             # wrong suit and rank
        g.move(tab(1, "H2"), FOUNDATION)
        g.move(tab(3, "H3"), FOUNDATION)
        self.assertEqual([c.id for c in g.state.foundations[0].to_list()], ["H1", "H2", "H3"])

    def test_aces_go_to_separate_piles(self):
        g = make_game(tableau=[([], ["H1"]), ([], ["S1"])])
        g.move(tab(0, "H1"), FOUNDATION)
        g.move(tab(1, "S1"), FOUNDATION)
        self.assertEqual(g.state.foundations[0].peek().id, "H1")
        self.assertEqual(g.state.foundations[1].peek().id, "S1")

    def test_specific_pile_is_checked(self):
        g = make_game(tableau=[([], ["H1"]), ([], ["S1"])])
        with self.assertRaises(MoveError):
            g.move(tab(0, "H1"), {"pile": "foundation", "index": 9})
        g.move(tab(0, "H1"), {"pile": "foundation", "index": 2})
        with self.assertRaises(MoveError):
            g.move(tab(1, "S1"), {"pile": "foundation", "index": 2})

    def test_only_one_card_at_a_time_and_only_top_card(self):
        g = make_game(tableau=[([], ["S2", "H1"])], foundations=[[], [], [], []])
        with self.assertRaises(MoveError):
            g.move(tab(0, "S2"), FOUNDATION)             # a 2-card run cannot go up

    def test_waste_to_foundation_and_tableau(self):
        g = make_game(tableau=[([], ["S7"])], waste=["H1", "H6"])
        g.move({"pile": "waste"}, col(0))                # H6 on S7
        g.move({"pile": "waste"}, FOUNDATION)            # H1
        self.assertTrue(g.state.waste.is_empty())
        self.assertEqual(g.state.foundations[0].peek().id, "H1")
        with self.assertRaises(MoveError):
            g.move({"pile": "waste"}, col(0))            # empty waste


class TestStockAndWaste(unittest.TestCase):
    def test_draw_is_fifo(self):
        g = KlondikeGame(seed=7)
        order = [c.id for c in g.state.stock.to_list()]
        drawn = []
        for _ in range(5):
            g.draw()
            drawn.append(g.state.waste.peek().id)
        self.assertEqual(drawn, order[:5])
        self.assertTrue(g.state.waste.peek().face_up)
        self.assertEqual(g.state.stock.size(), 19)
        self.assertEqual(g.state.integrity_problems(), [])

    def test_recycle_keeps_original_order(self):
        g = KlondikeGame(seed=7)
        order = [c.id for c in g.state.stock.to_list()]
        for _ in range(24):
            g.draw()
        self.assertTrue(g.state.stock.is_empty())
        self.assertEqual(g.state.waste.size(), 24)
        g.draw()                                          # recycle
        self.assertEqual([c.id for c in g.state.stock.to_list()], order)
        self.assertTrue(all(not c.face_up for c in g.state.stock.to_list()))
        g.draw()
        self.assertEqual(g.state.waste.peek().id, order[0])

    def test_draw_three(self):
        g = KlondikeGame(draw_count=3, seed=7)
        order = [c.id for c in g.state.stock.to_list()]
        g.draw()
        self.assertEqual([c.id for c in g.state.waste.to_list()], order[:3])
        self.assertEqual(g.state.waste.peek().id, order[2])
        for _ in range(7):
            g.draw()
        self.assertTrue(g.state.stock.is_empty())
        self.assertEqual(g.state.waste.size(), 24)

    def test_draw_with_nothing_left_is_rejected(self):
        # Put every card in the tableau/foundations so stock and waste are empty.
        g = KlondikeGame(seed=1)
        snap = g.state.snapshot()
        snap["tableau"][0]["visible"] += snap["stock"]      # artificial: dump the stock
        snap["stock"] = []
        g.state.restore(snap)
        self.assertTrue(g.state.stock.is_empty() and g.state.waste.is_empty())
        with self.assertRaises(MoveError):
            g.draw()

    def test_recycle_penalty(self):
        g = KlondikeGame(seed=7)
        g.state.score = 150
        for _ in range(24):
            g.draw()
        g.draw()
        self.assertEqual(g.state.score, 50)


class TestUndoRedo(unittest.TestCase):
    def test_undo_restores_everything_including_orientation(self):
        g = make_game(tableau=[(["C4", "D9"], ["H6"]), ([], ["S7"])])
        before = g.state.snapshot()
        g.move(tab(0, "H6"), col(1))
        after = g.state.snapshot()
        g.undo()
        self.assertEqual(g.state.snapshot(), before)
        self.assertFalse(g.state.locate("D9")["face_up"])
        g.redo()
        self.assertEqual(g.state.snapshot(), after)
        self.assertTrue(g.state.locate("D9")["face_up"])

    def test_new_move_clears_redo(self):
        g = KlondikeGame(seed=3)
        g.draw()
        g.draw()
        g.undo()
        self.assertTrue(g.history.can_redo())
        g.draw()
        self.assertFalse(g.history.can_redo())
        with self.assertRaises(MoveError):
            g.redo()

    def test_undo_redo_on_empty_history(self):
        g = KlondikeGame(seed=3)
        with self.assertRaises(MoveError):
            g.undo()
        with self.assertRaises(MoveError):
            g.redo()

    def test_undo_draw_restores_stock_order(self):
        g = KlondikeGame(seed=3)
        order = [c.id for c in g.state.stock.to_list()]
        g.draw()
        g.draw()
        g.undo()
        g.undo()
        self.assertEqual([c.id for c in g.state.stock.to_list()], order)
        self.assertTrue(g.state.waste.is_empty())

    def test_move_and_score_counters_follow_undo(self):
        g = make_game(tableau=[([], ["H1"])])
        g.move(tab(0, "H1"), FOUNDATION)
        self.assertEqual((g.state.moves, g.state.score), (1, 10))
        g.undo()
        self.assertEqual((g.state.moves, g.state.score), (0, 0))
        g.redo()
        self.assertEqual((g.state.moves, g.state.score), (1, 10))


class TestHints(unittest.TestCase):
    def test_foundation_hint_has_top_priority(self):
        g = make_game(tableau=[([], ["H1"]), ([], ["S7"])], waste=["D6"])
        hint = HintSystem(g).best_hint()
        self.assertEqual(hint["kind"], "foundation")
        self.assertIn("A♥", hint["message"])

    def test_tableau_hint_that_flips(self):
        g = make_game(tableau=[(["C4"], ["H6"]), ([], ["S7"])])
        hint = HintSystem(g).best_hint()
        self.assertEqual(hint["kind"], "tableau")
        self.assertIn("turns over", hint["message"])

    def test_draw_hint_when_nothing_else(self):
        g = make_game(tableau=[([], ["H6"]), ([], ["H9"])], stock=["C2"])
        hints = HintSystem(g).get_hints()
        self.assertEqual(hints[0]["kind"], "draw")

    def test_every_hint_is_a_legal_move(self):
        for seed in range(30):
            g = KlondikeGame(seed=seed)
            hs = HintSystem(g)
            for _ in range(15):
                for hint in hs.get_hints():
                    if hint["kind"] in ("draw", "recycle"):
                        continue
                    self.assertTrue(g.can_move(hint["source"], hint["target"]), hint)
                g.draw()

    def test_pointless_king_move_not_suggested(self):
        g = make_game(tableau=[([], ["S13"]), ([], [])], stock=["C2"])
        kinds = [h["kind"] for h in HintSystem(g).get_hints()]
        self.assertNotIn("tableau", kinds)


class TestWin(unittest.TestCase):
    def test_win_detected(self):
        done = [["%s%d" % (s, r) for r in range(1, 13)] for s in "HDCS"]
        g = make_game(tableau=[([], ["H13"]), ([], ["D13"]), ([], ["C13"]), ([], ["S13"])],
                      foundations=done)
        self.assertFalse(g.won)
        for i, card in enumerate(["H13", "D13", "C13"]):
            g.move(tab(i, card), FOUNDATION)
            self.assertFalse(g.won)
        message = g.move(tab(3, "S13"), FOUNDATION)
        self.assertTrue(g.won)
        self.assertIn("won", message.lower())
        self.assertTrue(g.state.is_won())
        self.assertGreater(g.bonus, 0)
        with self.assertRaises(MoveError):
            g.draw()
        with self.assertRaises(MoveError):
            g.undo()


class TestRestartAndNewGame(unittest.TestCase):
    def test_restart_replays_same_deal(self):
        g = KlondikeGame(seed=21)
        initial = g.state.snapshot()
        g.draw()
        g.draw()
        g.restart()
        self.assertEqual(g.state.snapshot(), initial)
        self.assertEqual((g.state.moves, g.state.score), (0, 0))
        self.assertFalse(g.history.can_undo())
        self.assertTrue(g.state.is_consistent())

    def test_new_game_gives_a_different_deal(self):
        g = KlondikeGame(seed=21)
        first = g.state.snapshot()
        g.new_game(seed=22)
        self.assertNotEqual(g.state.snapshot(), first)
        self.assertTrue(g.state.is_consistent())

    def test_new_game_changes_draw_mode(self):
        g = KlondikeGame()
        g.new_game(draw_count=3)
        self.assertEqual(g.draw_count, 3)
        with self.assertRaises(MoveError):
            g.new_game(draw_count=2)


class TestRandomPlay(unittest.TestCase):
    """Play thousands of random actions; the board must never become inconsistent."""

    def test_random_play_keeps_52_cards_and_undo_redo_works(self):
        rng = random.Random(2026)
        for seed in range(8):
            g = KlondikeGame(draw_count=1 if seed % 2 == 0 else 3, seed=seed)
            hs = HintSystem(g)
            for step in range(300):
                action = rng.random()
                if action < 0.15 and g.history.can_undo():
                    before_undo = g.state.snapshot()
                    g.undo()
                    g.redo()
                    self.assertEqual(g.state.snapshot(), before_undo)
                elif action < 0.25 and g.history.can_undo():
                    g.undo()
                else:
                    legal = [h for h in hs.get_hints() if h["kind"] not in ("draw", "recycle")]
                    if legal and rng.random() < 0.8:
                        h = rng.choice(legal)
                        g.move(h["source"], h["target"])
                    elif not (g.state.stock.is_empty() and g.state.waste.is_empty()):
                        g.draw()
                if g.won:
                    break
                self.assertEqual(g.state.integrity_problems(), [],
                                 "seed %d step %d" % (seed, step))


class TestFlaskApi(unittest.TestCase):
    def setUp(self):
        import app as app_module
        self.app_module = app_module
        self.client = app_module.app.test_client()
        app_module.game.new_game(1, seed=99)

    def test_state_and_no_card_leaks(self):
        data = self.client.get("/api/state").get_json()
        self.assertTrue(data["ok"])
        state = data["state"]
        self.assertEqual([len(c) for c in state["tableau"]], [1, 2, 3, 4, 5, 6, 7])
        self.assertEqual(state["stock"]["count"], 24)
        for column in state["tableau"]:
            for card in column[:-1]:
                self.assertEqual(card, {"face_up": False})   # hidden cards reveal nothing
            self.assertTrue(column[-1]["face_up"])

    def test_pages_and_static_files(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/static/css/style.css").status_code, 200)
        self.assertEqual(self.client.get("/static/js/game.js").status_code, 200)
        image = self.client.get("/static/images/card_back.png")
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image.mimetype, "image/png")
        css = self.client.get("/static/css/style.css").get_data(as_text=True)
        self.assertIn("/static/images/card_back.png", css)

    def test_draw_undo_redo_roundtrip(self):
        s0 = self.client.get("/api/state").get_json()["state"]
        d = self.client.post("/api/draw").get_json()
        self.assertTrue(d["ok"])
        self.assertEqual(d["state"]["stock"]["count"], 23)
        self.assertEqual(len(d["state"]["waste"]), 1)
        self.assertEqual(d["state"]["moves"], 1)
        u = self.client.post("/api/undo").get_json()
        self.assertEqual(u["state"]["stock"]["count"], 24)
        self.assertEqual(u["state"]["tableau"], s0["tableau"])
        r = self.client.post("/api/redo").get_json()
        self.assertEqual(len(r["state"]["waste"]), 1)

    def test_illegal_move_is_rejected_without_changing_state(self):
        before = self.client.get("/api/state").get_json()["state"]
        top = before["tableau"][0][0]
        bad = self.client.post("/api/move", json={
            "source": {"pile": "tableau", "index": 0, "card_id": top["id"]},
            "target": {"pile": "tableau", "index": 0}}).get_json()
        self.assertFalse(bad["ok"])
        self.assertTrue(bad["message"])
        after = self.client.get("/api/state").get_json()["state"]
        self.assertEqual(before["tableau"], after["tableau"])
        self.assertEqual(before["moves"], after["moves"])
        self.assertEqual(before["revision"], after["revision"])

    def test_garbage_requests_do_not_crash(self):
        for payload in (None, [], "text", {"source": 1}, {"source": {}, "target": {}}):
            if payload is None:
                resp = self.client.post("/api/move")
            else:
                resp = self.client.post("/api/move", json=payload)
            self.assertEqual(resp.status_code, 200)
            self.assertFalse(resp.get_json()["ok"])
        self.assertEqual(self.client.post("/api/new", json={"draw_count": 7}).get_json()["ok"], False)

    def test_targets_and_hint_endpoints(self):
        game = self.app_module.game
        game.state.restore({**make_game(tableau=[([], ["H6"]), ([], ["S7"])]).state.snapshot()})
        targets = self.client.post("/api/targets", json={"source": tab(0, "H6")}).get_json()
        self.assertEqual(targets["targets"], [col(1)])
        hint = self.client.get("/api/hint?n=0").get_json()
        self.assertTrue(hint["ok"])
        self.assertIn(hint["hint"]["kind"], ("tableau", "draw", "foundation", "waste"))
        bad = self.client.post("/api/targets", json={"source": {"pile": "waste"}}).get_json()
        self.assertFalse(bad["ok"])

    def test_new_and_restart(self):
        self.client.post("/api/draw")
        restarted = self.client.post("/api/restart").get_json()
        self.assertEqual(restarted["state"]["moves"], 0)
        self.assertEqual(restarted["state"]["stock"]["count"], 24)
        new = self.client.post("/api/new", json={"draw_count": 3}).get_json()
        self.assertEqual(new["state"]["draw_count"], 3)
        self.client.post("/api/new", json={"draw_count": 1})


if __name__ == "__main__":
    unittest.main()
