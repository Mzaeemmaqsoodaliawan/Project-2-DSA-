

import threading
import webbrowser

from flask import Flask, jsonify, render_template, request

from game_logic import KlondikeGame, MoveError
from hint_system import HintSystem

app = Flask(__name__)

app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0

game = KlondikeGame()                 # one game for this local, single-player app
hints = HintSystem(game)
lock = threading.Lock()               # Flask handles requests in threads; keep them in order


def body():
    """The JSON body of the request as a dict (never None, never crashes)."""
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def reply(ok, message, **extra):
    payload = {"ok": ok, "message": message, "state": game.to_dict()}
    payload.update(extra)
    return jsonify(payload)


def run_action(action):
    """Run a game action; turn a MoveError into a friendly JSON answer."""
    with lock:
        try:
            return reply(True, action())
        except MoveError as error:
            return reply(False, str(error))


# ---- pages -------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


# ---- API ---------------------------------------------------------------------
@app.route("/api/state")
def api_state():
    with lock:
        return reply(True, "Game loaded.")


@app.route("/api/new", methods=["POST"])
def api_new():
    data = body()
    draw_count = data.get("draw_count")
    if draw_count is not None and draw_count not in (1, 3):
        return reply(False, "Draw mode must be 1 or 3.")

    def action():
        game.new_game(draw_count)
        return "New game dealt. Good luck!"
    return run_action(action)


@app.route("/api/restart", methods=["POST"])
def api_restart():
    def action():
        game.restart()
        return "Game restarted with the same deal."
    return run_action(action)


@app.route("/api/draw", methods=["POST"])
def api_draw():
    return run_action(game.draw)


@app.route("/api/move", methods=["POST"])
def api_move():
    data = body()
    return run_action(lambda: game.move(data.get("source"), data.get("target")))


@app.route("/api/targets", methods=["POST"])
def api_targets():
    """Which piles could the picked-up card(s) legally go to?  (for highlighting)"""
    data = body()
    with lock:
        try:
            return reply(True, "", targets=game.legal_targets(data.get("source")))
        except MoveError as error:
            return reply(False, str(error), targets=[])


@app.route("/api/undo", methods=["POST"])
def api_undo():
    return run_action(game.undo)


@app.route("/api/redo", methods=["POST"])
def api_redo():
    return run_action(game.redo)


@app.route("/api/hint")
def api_hint():
    with lock:
        all_hints = hints.get_hints()
        if not all_hints:
            return reply(True, "No moves available. Try Undo, or start a new game.",
                         hint=None, total=0)
        try:
            n = int(request.args.get("n", 0))
        except ValueError:
            n = 0
        hint = all_hints[n % len(all_hints)]
        return reply(True, hint["message"], hint=hint, total=len(all_hints))


if __name__ == "__main__":
    # Open the browser automatically one second after the server starts.
    threading.Timer(1.0, lambda: webbrowser.open("http://127.0.0.1:5000")).start()
    app.run(host="127.0.0.1", port=5000, debug=False)
