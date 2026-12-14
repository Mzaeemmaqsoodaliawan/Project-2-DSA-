

from game_state import NUM_TABLEAU


class HintSystem:
    def __init__(self, game):
        self.game = game

    # ---- helpers -----------------------------------------------------------
    def _king_is_waiting(self):
        """Is there a King that could use an empty column right now?"""
        state = self.game.state
        waste_top = state.waste.peek()
        if waste_top is not None and waste_top.rank == 13:
            return True
        for pile in state.tableau:
            base = pile.visible.first()
            if base is not None and base.rank == 13 and not pile.hidden.is_empty():
                return True
        return False

    # ---- main entry --------------------------------------------------------
    def get_hints(self):
        """Return a list of hint dictionaries, best first."""
        game = self.game
        state = game.state
        hints = []
        if game.won:
            return hints

        # 1) to the foundation: waste card and every column's top card
        candidates = []
        waste_top = state.waste.peek()
        if waste_top is not None:
            candidates.append(({"pile": "waste"}, waste_top, "the waste pile"))
        for i, pile in enumerate(state.tableau):
            top = pile.top_card()
            if top is not None:
                candidates.append(({"pile": "tableau", "index": i, "card_id": top.id},
                                   top, "column %d" % (i + 1)))
        for source, card, where in candidates:
            f_index = game.resolve_foundation(card)
            if f_index is not None:
                hints.append({
                    "kind": "foundation", "priority": 100,
                    "message": "Move %s from %s to the foundation." % (card.name, where),
                    "source": source,
                    "target": {"pile": "foundation", "index": f_index},
                })

        # 2) tableau -> tableau
        king_waiting = self._king_is_waiting()
        for si, pile in enumerate(state.tableau):
            run = pile.visible.traverse()
            for pos, card in enumerate(run):
                is_base = (pos == 0)
                has_hidden = not pile.hidden.is_empty()
                source = {"pile": "tableau", "index": si, "card_id": card.id}
                for ti in range(NUM_TABLEAU):
                    if ti == si:
                        continue
                    target = {"pile": "tableau", "index": ti}
                    if not game.can_move(source, target):
                        continue
                    dest_top = state.tableau[ti].top_card()
                    onto = "onto %s in column %d" % (dest_top.name, ti + 1) if dest_top \
                        else "to the empty column %d" % (ti + 1)
                    cards_text = card.name if pos == len(run) - 1 else \
                        "%s (with the cards on top of it)" % card.name

                    if is_base and has_hidden:
                        priority, why = 80, "This turns over a face-down card in column %d." % (si + 1)
                    elif is_base and not has_hidden:
                        if dest_top is None or not king_waiting:
                            continue                      # pointless shuffle
                        priority, why = 50, "This empties column %d so a King can use it." % (si + 1)
                    else:
                        exposed = run[pos - 1]
                        if game.resolve_foundation(exposed) is None:
                            continue                      # pointless shuffle
                        priority, why = 70, "This frees %s, which can go to a foundation." % exposed.name
                    hints.append({
                        "kind": "tableau", "priority": priority,
                        "message": "Move %s from column %d %s. %s" % (cards_text, si + 1, onto, why),
                        "source": source, "target": target,
                    })

        # 3) waste -> tableau
        if waste_top is not None:
            source = {"pile": "waste"}
            for ti in range(NUM_TABLEAU):
                target = {"pile": "tableau", "index": ti}
                if game.can_move(source, target):
                    dest_top = state.tableau[ti].top_card()
                    onto = "onto %s in column %d" % (dest_top.name, ti + 1) if dest_top \
                        else "to the empty column %d" % (ti + 1)
                    hints.append({
                        "kind": "waste", "priority": 60,
                        "message": "Move %s from the waste pile %s." % (waste_top.name, onto),
                        "source": source, "target": target,
                    })

        # 4) draw / recycle
        if not state.stock.is_empty():
            hints.append({"kind": "draw", "priority": 10,
                          "message": "No better move: draw from the stockpile.",
                          "source": {"pile": "stock"}, "target": {"pile": "stock"}})
        elif not state.waste.is_empty():
            hints.append({"kind": "recycle", "priority": 5,
                          "message": "Turn the waste pile over to reuse its cards (click the stockpile).",
                          "source": {"pile": "stock"}, "target": {"pile": "stock"}})

        hints.sort(key=lambda h: -h["priority"])         # stable sort keeps discovery order
        return hints

    def best_hint(self):
        hints = self.get_hints()
        return hints[0] if hints else None
