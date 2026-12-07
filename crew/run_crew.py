"""Startet eine Mars-Colony-Episode mit LLM-Agenten -- mit oder ohne Crew-Rollen.

Beispiele (im Ordner ~/razia/mars_colony, nach `source ~/razia/start.sh`):
    python -m crew.run_crew --sols 3 --parallel                      # kurzer Test mit Rollen
    python -m crew.run_crew --condition plain --sols 3 --parallel    # 4 identische Agenten

Fabians Engine (marscolony/) bleibt unverändert. Wir verwenden nur seine
Bausteine: run_episode (Simulation), OpenAICompatClient (LLM-Anfragen).
"""

import argparse
import hashlib
import json
import os
import sys
import urllib.error
import urllib.request

from marscolony.harness import OpenAICompatClient, prompt_info
import marscolony.runner as runner
from marscolony.runner import run_episode

from crew.memory import load_log, render_log
from crew.role_policy import ROLES_PATH, Mailbox, RolePolicy, load_roles

BASE_URL = "https://api.ai.ustp.host/v1"
DEFAULT_MODEL = "vllm/Qwen3.8-27B-FP8"


class NoThinkClient(OpenAICompatClient):
    """Wie Fabians Client, schickt aber zusätzlich 'Denkmodus aus' mit.

    Ohne das denkt Qwen3 vor jeder Antwort lange nach (langsam, und der
    Denk-Text kann das JSON stören). Gleiche Einstellung wie in hello_hermes.py.
    """

    def complete(self, system: str, messages: list) -> str:
        base = {
            "model": self.model,
            "temperature": self.temperature,
            "messages": [{"role": "system", "content": system}] + messages,
        }
        # 'enable_thinking' ist ein Qwen-Knopf; Modelle mit Mistral-Tokeniser
        # antworten darauf mit HTTP 400 — wir senden ohne ihn erneut.
        payloads = [dict(base, chat_template_kwargs={"enable_thinking": False}), base]
        for attempt in range(3):
            payload = payloads[0] if attempt == 0 else payloads[1]
            req = urllib.request.Request(
                self.url,
                data=json.dumps(payload).encode(),
                headers={"Content-Type": "application/json",
                         "Authorization": f"Bearer {self.api_key}"},
            )
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    body = json.loads(r.read().decode())
                msg = body["choices"][0]["message"]
                out = msg.get("content") or ""
                if out.strip():
                    return out
                # Reasoning-Modelle liefern content=null und schreiben alles in
                # 'reasoning' — letztes flache JSON aus dem Denktext ist die Aktion.
                import re
                think = msg.get("reasoning") or msg.get("reasoning_content") or ""
                cand = re.findall(r"\{[^{}]*\}", think)
                return cand[-1] if cand else ""
            except urllib.error.HTTPError as e:
                if e.code == 400 and attempt == 0:
                    continue                     # ohne chat_template_kwargs erneut
                continue
            except (urllib.error.URLError, KeyError, TimeoutError,
                    json.JSONDecodeError):
                continue
        return ""                               # leer -> Engine zählt es als INVALID_JSON


def file_sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def print_crew_log(trace_path: str, roles: dict) -> None:
    """Gibt pro Sol aus: wer hat was gemacht, und warum (rationale)."""
    with open(trace_path, encoding="utf-8") as f:
        ticks = [json.loads(line) for line in f]
    for t in ticks:
        if t.get("kind") != "tick":
            continue
        print(f"\n--- Sol {t['tick']} ---")
        for a in t["actions"]:
            name = roles.get(a["agent"], {}).get("name", a["agent"])
            action = dict(a["action"])
            why = action.pop("rationale", "")
            said = action.pop("say", "")
            status = "ok" if a["status"] == "ok" else f"ABGELEHNT: {a['reason']}"
            print(f"  {name:<7} {json.dumps(action):<45} {status}")
            if why:
                print(f"          \"{why}\"")
            if said:
                print(f"          FUNK: \"{said}\"")
        for d in t.get("deaths") or []:
            print(f"  !!! TOD: {d}")


def add_crew_alive():
    """Fügt jeder Beobachtung die Zahl der lebenden Astronauten hinzu.

    Fabians Datei bleibt unverändert: Wir ersetzen nur zur Laufzeit die
    Funktion, mit der der Runner die Beobachtung baut.
    """
    original = runner.observation

    def observation_with_crew(state, agent_id):
        obs = original(state, agent_id)
        obs["crew_alive"] = sum(1 for a in state["agents"] if a["alive"])
        return obs

    runner.observation = observation_with_crew


def main(argv=None):
    p = argparse.ArgumentParser(description="Mars Colony mit Crew-Rollen")
    p.add_argument("--condition", choices=["roles", "plain"], default="roles",
                   help="roles = Crew mit Rollen, plain = ohne Rollen (beide mit Begründung)")
    p.add_argument("--talk", action="store_true",
                   help="Agenten können miteinander reden (Nachricht kommt im nächsten Sol an)")
    p.add_argument("--report", action="store_true",
                   help="Agenten sehen jeden Sol, für wie viele die Produktion reicht")
    p.add_argument("--memory", default=None, metavar="LOGBUCH",
                   help="Logbuch früherer Crews in den Prompt (erstellt mit: python -m crew.memory build)")
    p.add_argument("--roles", default=None, metavar="JSON",
                   help="Rollen-Datei (Standard: crew/roles.json) — z.B. crew/roles_duties.json")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--agents", type=int, default=4)
    p.add_argument("--sols", type=int, default=3)
    p.add_argument("--scenario", default="baseline4")
    p.add_argument("--model", default=os.environ.get("MARS_MODEL", DEFAULT_MODEL))
    p.add_argument("--base-url", default=BASE_URL)
    p.add_argument("--out", default=None,
                   help="Trace-Datei (Standard: runs/<condition>_s<seed>.trace.jsonl)")
    p.add_argument("--parallel", action="store_true",
                   help="die 4 LLM-Anfragen pro Sol gleichzeitig schicken (schneller)")
    args = p.parse_args(argv)

    # 1) API-Key aus der Umgebung (nie in den Code schreiben!)
    api_key = os.environ.get("VLLM_API_KEY")
    if not api_key:
        sys.exit("Fehler: VLLM_API_KEY fehlt. Zuerst: source ~/razia/start.sh")

    # eigener Dateiname, damit Läufe ohne Reden nicht überschrieben werden
    tag = (args.condition + ("_talk" if args.talk else "") + ("_report" if args.report else "")
           + ("_mem" if args.memory else ""))
    out = args.out or f"runs/{tag}_s{args.seed}.trace.jsonl"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    # 2) Ein gemeinsamer LLM-Client für alle Agenten
    client = NoThinkClient(args.base_url, api_key, args.model)

    # 3) Für jeden Agenten ein Policy-Objekt. Die Engine ruft factory() in der
    #    Reihenfolge a1, a2, a3, a4 auf (wie in Fabians __main__.py).
    roles = load_roles(args.roles) if args.condition == "roles" else {}
    counter = {"n": 0}
    if args.report:
        add_crew_alive()
    mailbox = Mailbox() if args.talk else None     # EIN Postfach für alle
    # Gedächtnis: dasselbe Logbuch für alle 4 Agenten (None = aus)
    memory_text = render_log(load_log(args.memory)) if args.memory else None

    def factory():
        counter["n"] += 1
        agent_id = f"a{counter['n']}"
        # Beide Gruppen nutzen RolePolicy -> beide schreiben eine Begründung.
        # "plain" bekommt roles = {} -> keine Rolle. Einziger Unterschied: die Rolle.
        return RolePolicy(client, agent_id, roles=roles, mailbox=mailbox,
                          report=args.report, memory_text=memory_text)

    print(f"Starte: {tag}, Modell {args.model}, Seed {args.seed}, "
          f"{args.sols} Sols, {args.agents} Agenten ...")

    # 4) Simulation laufen lassen (Fabians Engine)
    result = run_episode(
        args.seed, args.agents, args.sols, out,
        scenario=args.scenario,
        policy_factory=factory,
        llm_log_path=out + ".llm.jsonl",
        prompt_info=prompt_info(model_id=args.model),
        parallel=args.parallel,
    )

    # 5) Experiment-Infos speichern (Fabians Trace-Kopf kennt keine Rollen)
    meta = {
        "condition": args.condition,
        "talk": args.talk,
        "report": args.report,
        "memory": args.memory,                  # welches Logbuch (None = ohne Gedächtnis)
        "memory_sha256": file_sha256(args.memory) if args.memory else None,
        "seed": args.seed, "sols": args.sols, "agents": args.agents,
        "scenario": args.scenario, "model": args.model,
        "roles_sha256": file_sha256(args.roles or ROLES_PATH) if args.condition == "roles" else None,
        "roles": roles,
        "rationale_requested": True,            # beide Gruppen (fairer Vergleich)
        "trace": out,
    }
    with open(out + ".crew.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)

    # 6) Ausgabe: Crew-Protokoll + Ergebnis
    print_crew_log(out, roles)
    print("\n=== Ergebnis ===")
    print(json.dumps(result, indent=2, sort_keys=True))
    print(f"\nDateien: {out}  |  {out}.llm.jsonl  |  {out}.crew.json")


if __name__ == "__main__":
    main()
