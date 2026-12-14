
from stack import Stack
from fifo_queue import Queue
from tableau import TableauPile

NUM_TABLEAU = 7
NUM_FOUNDATIONS = 4


class GameState:
    def __init__(self):
        self.cards_by_id = {}        # HashMap: id -> Card
        self.card_index = {}         # HashMap: id -> location info
        self.pile_map = {}           # HashMap: pile name -> pile object

        self.stock = Queue()
        self.waste = Stack()
        self.foundations = [Stack() for _ in range(NUM_FOUNDATIONS)]
        self.tableau = [TableauPile(i) for i in range(NUM_TABLEAU)]

        self.score = 0
        self.moves = 0
        self._register_piles()

    # ---- dictionaries ----------------------------------------------------
    def _register_piles(self):
        """Fill pile_map so any pile can be found from its name in O(1)."""
        self.pile_map = {"stock": self.stock, "waste": self.waste}
        for i, pile in enumerate(self.foundations):
            self.pile_map["foundation:%d" % i] = pile
        for i, pile in enumerate(self.tableau):
            self.pile_map["tableau:%d" % i] = pile

    def get_pile(self, name, index=None):
        """Look a pile up by name, e.g. get_pile('tableau', 3)."""
        key = name if index is None else "%s:%d" % (name, index)
        return self.pile_map[key]

    def rebuild_index(self):
        """
        Rebuild card_index from the piles.
        card_index[id] = {"pile": "tableau", "index": 2, "position": 4, "face_up": True}
        """
        index = {}

        def put(card, pile, idx, position):
            index[card.id] = {"pile": pile, "index": idx,
                              "position": position, "face_up": card.face_up}

        for pos, card in enumerate(self.stock.to_list()):
            put(card, "stock", None, pos)
        for pos, card in enumerate(self.waste.to_list()):
            put(card, "waste", None, pos)
        for i, pile in enumerate(self.foundations):
            for pos, card in enumerate(pile.to_list()):
                put(card, "foundation", i, pos)
        for i, pile in enumerate(self.tableau):
            for pos, card in enumerate(pile.all_cards()):
                put(card, "tableau", i, pos)
        self.card_index = index

    def locate(self, card_id):
        """Where is this card?  Returns the info dict or None."""
        return self.card_index.get(card_id)

    # ---- dealing ---------------------------------------------------------
    def deal(self, deck):
        """
        Deal a shuffled Deck.
        Column k receives k+1 cards (1..7), only the last one face-up.
        The 24 remaining cards go into the stock queue, face-down.
        """
        self.clear_board()
        self.cards_by_id = {card.id: card for card in deck.cards}

        columns = [[] for _ in range(NUM_TABLEAU)]
        for row in range(NUM_TABLEAU):                 # deal row by row, like a real table
            for col in range(row, NUM_TABLEAU):
                columns[col].append(deck.deal_card())
        for pile, cards in zip(self.tableau, columns):
            pile.deal_initial(cards)

        while not deck.is_empty():                     # the rest is the stockpile
            card = deck.deal_card()
            card.face_up = False
            self.stock.enqueue(card)

        self.score = 0
        self.moves = 0
        self.rebuild_index()

    def clear_board(self):
        self.stock.clear()
        self.waste.clear()
        for pile in self.foundations:
            pile.clear()
        for pile in self.tableau:
            pile.clear()
        self.card_index = {}

    # ---- snapshots (used by Undo / Redo and by the tests) ------------------
    def snapshot(self):
        """A plain-dict copy of the whole board (only card ids, no objects)."""
        return {
            "stock": [c.id for c in self.stock.to_list()],
            "waste": [c.id for c in self.waste.to_list()],
            "foundations": [[c.id for c in f.to_list()] for f in self.foundations],
            "tableau": [{"hidden": [c.id for c in p.hidden.to_list()],
                         "visible": [c.id for c in p.visible.traverse()]}
                        for p in self.tableau],
            "score": self.score,
            "moves": self.moves,
        }

    def restore(self, snap):
        """
        Put the board back exactly as it was in `snap`.
        The orientation of every card is restored from the pile it belongs to:
        stock/hidden = face-down, everything else = face-up.
        """
        self.clear_board()
        cards = self.cards_by_id

        for card_id in snap["stock"]:
            card = cards[card_id]
            card.face_up = False
            self.stock.enqueue(card)
        for card_id in snap["waste"]:
            card = cards[card_id]
            card.face_up = True
            self.waste.push(card)
        for pile, ids in zip(self.foundations, snap["foundations"]):
            for card_id in ids:
                card = cards[card_id]
                card.face_up = True
                pile.push(card)
        for pile, part in zip(self.tableau, snap["tableau"]):
            for card_id in part["hidden"]:
                card = cards[card_id]
                card.face_up = False
                pile.hidden.push(card)
            for card_id in part["visible"]:
                card = cards[card_id]
                card.face_up = True
                pile.visible.insert(card)

        self.score = snap["score"]
        self.moves = snap["moves"]
        self.rebuild_index()

    # ---- checks ----------------------------------------------------------
    def is_won(self):
        return all(f.size() == 13 for f in self.foundations)

    def integrity_problems(self):
        """
        Return a list of problems (empty list = the board is healthy).
        Checks: exactly 52 distinct cards, correct orientation, valid
        foundations and valid face-up runs.
        """
        problems = []
        seen = []
        for card in self.stock.to_list():
            seen.append(card.id)
            if card.face_up:
                problems.append("stock card %s is face-up" % card.id)
        for card in self.waste.to_list():
            seen.append(card.id)
            if not card.face_up:
                problems.append("waste card %s is face-down" % card.id)
        for i, pile in enumerate(self.foundations):
            cards = pile.to_list()
            for pos, card in enumerate(cards):
                seen.append(card.id)
                if not card.face_up:
                    problems.append("foundation card %s is face-down" % card.id)
                if card.rank != pos + 1 or card.suit != cards[0].suit:
                    problems.append("foundation %d is out of order" % i)
        for i, pile in enumerate(self.tableau):
            for card in pile.hidden.to_list():
                seen.append(card.id)
                if card.face_up:
                    problems.append("hidden card %s is face-up" % card.id)
            for card in pile.visible.traverse():
                seen.append(card.id)
                if not card.face_up:
                    problems.append("visible card %s is face-down" % card.id)
            if not pile.run_is_valid():
                problems.append("tableau %d run is not a valid sequence" % i)
            if pile.visible.is_empty() and not pile.hidden.is_empty():
                problems.append("tableau %d has hidden cards but no face-up card" % i)
        if len(seen) != 52 or len(set(seen)) != 52:
            problems.append("expected 52 distinct cards, found %d (%d distinct)"
                            % (len(seen), len(set(seen))))
        return problems

    def is_consistent(self):
        return not self.integrity_problems()
