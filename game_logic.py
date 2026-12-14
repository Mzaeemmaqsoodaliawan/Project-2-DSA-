

import random
import time

from deck import Deck
from game_state import GameState, NUM_TABLEAU, NUM_FOUNDATIONS
from undo_redo import UndoRedoManager

# ---- scoring (same idea as classic Windows Solitaire) -------------------------
POINTS_WASTE_TO_TABLEAU = 5
POINTS_TO_FOUNDATION = 10
POINTS_FLIP = 5
POINTS_FOUNDATION_TO_TABLEAU = -15
POINTS_RECYCLE_DRAW_1 = -100
POINTS_RECYCLE_DRAW_3 = -20


class MoveError(Exception):
    """Raised when a requested move or action is not allowed."""


class MovePlan:
    """The result of validating a move: what moves, from where, to where."""

    def __init__(self, cards, src_kind, src_index, dst_kind, dst_index):
        self.cards = cards
        self.src_kind = src_kind
        self.src_index = src_index
        self.dst_kind = dst_kind
        self.dst_index = dst_index


class KlondikeGame:
    def __init__(self, draw_count=1, seed=None):
        self.state = GameState()
        self.history = UndoRedoManager()
        self.draw_count = 1
        self.won = False
        self.bonus = 0
        self.revision = 0                  # increases on every change (lets the browser detect desync)
        self.initial_order = []            # deck order of the current deal (for Restart)
        self._elapsed_before = 0.0
        self._timer_start = None
        self.new_game(draw_count, seed)

    # =========================================================================
    #  Starting a game
    # =========================================================================
    def new_game(self, draw_count=None, seed=None):
        """Shuffle a fresh deck and deal a brand-new game."""
        if draw_count is not None:
            if draw_count not in (1, 3):
                raise MoveError("Draw mode must be 1 or 3.")
            self.draw_count = draw_count
        deck = Deck()
        deck.shuffle(random.Random(seed))
        self.initial_order = deck.order()
        self._start(deck)

    def restart(self):
        """Replay the SAME deal from the beginning."""
        self._start(Deck.from_order(self.initial_order))

    def _start(self, deck):
        self.state.deal(deck)
        self.history.reset()
        self.won = False
        self.bonus = 0
        self._elapsed_before = 0.0
        self._timer_start = None
        self.revision += 1

    # =========================================================================
    #  Timer
    # =========================================================================
    def _start_timer(self):
        if self._timer_start is None and not self.won:
            self._timer_start = time.monotonic()

    def _stop_timer(self):
        if self._timer_start is not None:
            self._elapsed_before += time.monotonic() - self._timer_start
            self._timer_start = None

    def elapsed(self):
        total = self._elapsed_before
        if self._timer_start is not None:
            total += time.monotonic() - self._timer_start
        return total

    # =========================================================================
    #  Move validation  (the heart of the rules)
    # =========================================================================
    @staticmethod
    def _read_index(value, limit):
        if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < limit:
            raise MoveError("Invalid pile number.")
        return value

    def _read_source(self, source):
        """Validate a source location and return (kind, index, cards_to_move)."""
        if not isinstance(source, dict):
            raise MoveError("Invalid move request.")
        kind = source.get("pile")
        state = self.state

        if kind == "waste":
            card = state.waste.peek()
            if card is None:
                raise MoveError("The waste pile is empty.")
            return "waste", None, [card]

        if kind == "foundation":
            index = self._read_index(source.get("index"), NUM_FOUNDATIONS)
            card = state.foundations[index].peek()
            if card is None:
                raise MoveError("That foundation pile is empty.")
            return "foundation", index, [card]

        if kind == "tableau":
            index = self._read_index(source.get("index"), NUM_TABLEAU)
            card_id = source.get("card_id")
            # 1) quick dictionary lookup: is this card face-up in this column?
            where = state.locate(card_id) if isinstance(card_id, str) else None
            if (where is None or where["pile"] != "tableau" or where["index"] != index
                    or not where["face_up"]):
                raise MoveError("That card cannot be moved (it is face-down or not in that column).")
            # 2) linked list: collect the run from that card to the end of the column
            run = state.tableau[index].visible.get_from(card_id)
            if not run:
                raise MoveError("That card cannot be moved.")
            return "tableau", index, run

        raise MoveError("Unknown source pile.")

    def resolve_foundation(self, card):
        """Which foundation pile can accept `card`?  Returns its index or None."""
        for i, pile in enumerate(self.state.foundations):
            top = pile.peek()
            if top is not None and top.suit == card.suit and card.rank == top.rank + 1:
                return i
        if card.rank == 1:
            for i, pile in enumerate(self.state.foundations):
                if pile.is_empty():
                    return i
        return None

    def check_move(self, source, target):
        """Validate a move.  Returns a MovePlan or raises MoveError."""
        if self.won:
            raise MoveError("You already won! Start a new game to play again.")
        src_kind, src_index, cards = self._read_source(source)
        if not isinstance(target, dict):
            raise MoveError("Invalid move request.")
        dst_kind = target.get("pile")
        first = cards[0]

        # ---- target: a tableau column -------------------------------------
        if dst_kind == "tableau":
            dst_index = self._read_index(target.get("index"), NUM_TABLEAU)
            if src_kind == "tableau" and src_index == dst_index:
                raise MoveError("The card is already in that column.")
            top = self.state.tableau[dst_index].top_card()
            if top is None:
                if first.rank != 13:
                    raise MoveError("Only a King can be placed in an empty column.")
            else:
                if top.color == first.color:
                    raise MoveError("Colors must alternate (%s cannot go on %s)."
                                    % (first.name, top.name))
                if top.rank != first.rank + 1:
                    raise MoveError("%s cannot go on %s: ranks must descend by one."
                                    % (first.name, top.name))
            return MovePlan(cards, src_kind, src_index, "tableau", dst_index)

        # ---- target: a foundation pile ------------------------------------
        if dst_kind == "foundation":
            if src_kind == "foundation":
                raise MoveError("Cards cannot move from one foundation to another.")
            if len(cards) != 1:
                raise MoveError("Only one card at a time can go to a foundation.")
            card = cards[0]
            wanted = target.get("index")
            if wanted is None:
                dst_index = self.resolve_foundation(card)
                if dst_index is None:
                    raise MoveError("%s cannot go to a foundation yet "
                                    "(start with an Ace, then build up by suit)." % card.name)
            else:
                dst_index = self._read_index(wanted, NUM_FOUNDATIONS)
                top = self.state.foundations[dst_index].peek()
                if top is None:
                    if card.rank != 1:
                        raise MoveError("A foundation pile must start with an Ace.")
                elif top.suit != card.suit or card.rank != top.rank + 1:
                    raise MoveError("%s cannot go on %s in the foundation." % (card.name, top.name))
            return MovePlan(cards, src_kind, src_index, "foundation", dst_index)

        raise MoveError("Unknown target pile.")

    def can_move(self, source, target):
        """True/False version of check_move()."""
        try:
            self.check_move(source, target)
            return True
        except MoveError:
            return False

    def legal_targets(self, source):
        """
        Every place the card(s) at `source` could legally go (used for highlighting).
        Raises MoveError if `source` itself is not a movable card.
        """
        self._read_source(source)
        targets = []
        for i in range(NUM_TABLEAU):
            target = {"pile": "tableau", "index": i}
            if self.can_move(source, target):
                targets.append(target)
        try:
            plan = self.check_move(source, {"pile": "foundation"})
            targets.append({"pile": "foundation", "index": plan.dst_index})
        except MoveError:
            pass
        return targets

    # =========================================================================
    #  Making moves
    # =========================================================================
    def move(self, source, target):
        """Validate and perform a move.  Returns a message for the player."""
        plan = self.check_move(source, target)        # raises MoveError if illegal
        before = self.state.snapshot()
        try:
            message = self._execute(plan)
        except Exception:                             # should never happen; stay safe
            self.state.restore(before)
            raise MoveError("The move could not be completed.")
        self.history.record(before)                   # Undo history gets the old board
        self.state.moves += 1
        self._start_timer()
        self.state.rebuild_index()
        message += self._check_win()
        self.revision += 1
        return message

    def _execute(self, plan):
        state = self.state
        src_name = "waste" if plan.src_kind == "waste" else "%s:%d" % (plan.src_kind, plan.src_index)
        dst_name = "%s:%d" % (plan.dst_kind, plan.dst_index)
        src_pile = state.pile_map[src_name]
        dst_pile = state.pile_map[dst_name]

        # --- take the cards from the source pile (a Stack or a LinkedList) ---
        if plan.src_kind == "tableau":
            cards = src_pile.take_run(plan.cards[0].id)
        else:
            cards = [src_pile.pop()]

        # --- put them on the destination pile ---------------------------------
        if plan.dst_kind == "tableau":
            dst_pile.add_run(cards)
        else:
            dst_pile.push(cards[0])

        # --- automatic flip of the card that was uncovered --------------------
        flipped = None
        if plan.src_kind == "tableau":
            flipped = src_pile.auto_flip()

        # --- scoring -----------------------------------------------------------
        points = 0
        if plan.dst_kind == "foundation":
            points += POINTS_TO_FOUNDATION
        elif plan.src_kind == "waste":
            points += POINTS_WASTE_TO_TABLEAU
        elif plan.src_kind == "foundation":
            points += POINTS_FOUNDATION_TO_TABLEAU
        if flipped is not None:
            points += POINTS_FLIP
        state.score = max(0, state.score + points)

        # --- message -----------------------------------------------------------
        names = cards[0].name if len(cards) == 1 else "%d cards (%s ... %s)" % (
            len(cards), cards[0].name, cards[-1].name)
        if plan.dst_kind == "foundation":
            message = "Moved %s to the foundation." % names
        else:
            message = "Moved %s to column %d." % (names, plan.dst_index + 1)
        if flipped is not None:
            message += " Turned over %s." % flipped.name
        return message

    def draw(self):
        """
        Click on the stockpile.
          * stock not empty -> dequeue 1 (or 3) cards from the FRONT of the
                               queue and push them, face-up, on the waste stack
          * stock empty     -> recycle: move the whole waste pile back into the
                               queue (oldest card first), face-down
        """
        if self.won:
            raise MoveError("You already won! Start a new game to play again.")
        state = self.state
        if state.stock.is_empty() and state.waste.is_empty():
            raise MoveError("There are no cards left to draw.")

        before = state.snapshot()
        if state.stock.is_empty():
            cards = state.waste.to_list()             # bottom -> top = order they were drawn
            state.waste.clear()
            for card in cards:
                card.face_up = False
                state.stock.enqueue(card)             # first drawn comes out first again
            penalty = POINTS_RECYCLE_DRAW_1 if self.draw_count == 1 else POINTS_RECYCLE_DRAW_3
            state.score = max(0, state.score + penalty)
            message = "Waste pile turned over and returned to the stock."
        else:
            count = min(self.draw_count, state.stock.size())
            drawn = []
            for _ in range(count):
                card = state.stock.dequeue()          # FIFO: oldest card first
                card.face_up = True
                state.waste.push(card)
                drawn.append(card)
            message = "Drew %s." % (drawn[0].name if count == 1 else
                                    "%d cards (top card %s)" % (count, drawn[-1].name))

        self.history.record(before)
        state.moves += 1
        self._start_timer()
        state.rebuild_index()
        self.revision += 1
        return message

    # =========================================================================
    #  Undo / Redo
    # =========================================================================
    def undo(self):
        if self.won:
            raise MoveError("The game is finished. Start a new game or restart.")
        if not self.history.can_undo():
            raise MoveError("Nothing to undo.")
        previous = self.history.undo(self.state.snapshot())
        self.state.restore(previous)
        self.revision += 1
        return "Move undone."

    def redo(self):
        if self.won:
            raise MoveError("The game is finished. Start a new game or restart.")
        if not self.history.can_redo():
            raise MoveError("Nothing to redo.")
        following = self.history.redo(self.state.snapshot())
        self.state.restore(following)
        self.revision += 1
        return "Move redone."

    # =========================================================================
    #  Win detection
    # =========================================================================
    def _check_win(self):
        if self.state.is_won():
            self.won = True
            self._stop_timer()
            seconds = max(30, int(self.elapsed()))
            self.bonus = 700000 // seconds           # time bonus, like classic Solitaire
            self.state.score += self.bonus
            return " You won!"
        return ""

    # =========================================================================
    #  Data for the browser
    # =========================================================================
    def to_dict(self):
        state = self.state
        return {
            "stock": {"count": state.stock.size()},
            "waste": [c.to_dict() for c in state.waste.to_list()],
            "foundations": [{"count": f.size(),
                             "cards": [c.to_dict() for c in f.to_list()[-2:]]}
                            for f in state.foundations],
            "tableau": [[c.to_dict() for c in pile.all_cards()] for pile in state.tableau],
            "score": state.score,
            "moves": state.moves,
            "elapsed": round(self.elapsed(), 2),
            "timer_running": self._timer_start is not None and not self.won,
            "won": self.won,
            "bonus": self.bonus,
            "can_undo": self.history.can_undo() and not self.won,
            "can_redo": self.history.can_redo() and not self.won,
            "draw_count": self.draw_count,
            "revision": self.revision,
        }
