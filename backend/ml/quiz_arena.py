"""
Real-Time Multiplayer Quiz Arena Engine:
- Room creation, 6-char room codes, live lobby browser, WebSocket synchronization
- Speed + Streak scoring, per-option vote distribution, hardest-question analytics
- Optional AI Challenger Bots (Ada Bot, Hinton Bot, Turing Bot) for solo/mixed matches
"""

import asyncio
from dataclasses import dataclass, field
import random
import secrets
import string
import time
from typing import Any, Optional
from fastapi import WebSocket

from backend.core.logger import logger
from backend.db import crud
from backend.db.database import SessionLocal
from backend.ml.quiz_and_grader import QuizAndGraderEngine

AVATAR_POOL = ["🦊", "🦉", "🐼", "🦁", "🐙", "🦄", "🐧", "🐯", "🐝", "🐬"]
BOT_PROFILES = [
    {"name": "Ada Bot", "avatar": "🤖", "accuracy": 0.82, "speed_range": (0.35, 0.72)},
    {"name": "Hinton Bot", "avatar": "🧠", "accuracy": 0.75, "speed_range": (0.45, 0.85)},
    {"name": "Turing Bot", "avatar": "⚡", "accuracy": 0.68, "speed_range": (0.25, 0.65)},
]


def _generate_room_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(6))


@dataclass
class ArenaPlayer:
    player_id: str
    name: str
    avatar: str
    is_host: bool = False
    is_bot: bool = False
    score: int = 0
    streak: int = 0
    best_streak: int = 0
    correct_count: int = 0
    answered_count: int = 0
    current_answer: Optional[str] = None
    last_points_earned: int = 0
    connected: bool = True
    bot_accuracy: float = 0.75


@dataclass
class ArenaRoom:
    room_code: str
    title: str
    topic: str
    difficulty: str
    seconds_per_question: int
    questions: list[dict[str, Any]]
    host_id: str
    status: str = "lobby"  # lobby | question | reveal | finished
    current_index: int = -1
    question_started_at: float = 0.0
    players: dict[str, ArenaPlayer] = field(default_factory=dict)
    sockets: dict[str, set[WebSocket]] = field(default_factory=dict)
    question_stats: list[dict[str, Any]] = field(default_factory=list)
    round_reveal: Optional[dict[str, Any]] = None
    timer_task: Optional[asyncio.Task] = None
    saved_to_db: bool = False
    created_at: float = field(default_factory=time.time)

    def leaderboard(self) -> list[dict[str, Any]]:
        ordered = sorted(
            self.players.values(),
            key=lambda p: (p.score, p.correct_count, -p.answered_count),
            reverse=True,
        )
        return [
            {
                "rank": idx + 1,
                "player_id": p.player_id,
                "name": p.name,
                "avatar": p.avatar,
                "is_host": p.is_host,
                "is_bot": p.is_bot,
                "score": p.score,
                "streak": p.streak,
                "best_streak": p.best_streak,
                "correct_count": p.correct_count,
                "answered_current": p.current_answer is not None,
                "last_points_earned": p.last_points_earned,
                "connected": p.connected,
            }
            for idx, p in enumerate(ordered)
        ]

    def snapshot(self) -> dict[str, Any]:
        remaining = 0
        q_payload = None
        if 0 <= self.current_index < len(self.questions):
            q = self.questions[self.current_index]
            if self.status == "question":
                elapsed = time.time() - self.question_started_at
                remaining = max(0, int(round(self.seconds_per_question - elapsed)))
            q_payload = {
                "index": self.current_index,
                "total": len(self.questions),
                "topic": q.get("topic", self.topic),
                "question": q["question"],
                "options": q["options"],
                "time_limit": self.seconds_per_question,
                "remaining_sec": remaining,
                "source": q.get("source", ""),
            }

        answered_count = sum(1 for p in self.players.values() if p.current_answer is not None)
        final_summary = None
        if self.status == "finished":
            lb = self.leaderboard()
            total_possible = max(1, len(self.players) * len(self.questions))
            total_correct = sum(p.correct_count for p in self.players.values())
            hardest = None
            if self.question_stats:
                hardest = min(self.question_stats, key=lambda s: s["accuracy"])
            final_summary = {
                "podium": lb[:3],
                "class_accuracy": round((total_correct / total_possible) * 100.0, 1),
                "hardest_question": hardest,
                "question_stats": self.question_stats,
            }

        return {
            "room_code": self.room_code,
            "title": self.title,
            "topic": self.topic,
            "difficulty": self.difficulty,
            "status": self.status,
            "host_id": self.host_id,
            "total_questions": len(self.questions),
            "seconds_per_question": self.seconds_per_question,
            "answered_count": answered_count,
            "players_count": len(self.players),
            "players": self.leaderboard(),
            "current_question": q_payload,
            "round_reveal": self.round_reveal,
            "final_summary": final_summary,
        }


class ArenaManager:
    """Singleton manager coordinating multiplayer quiz rooms and WebSocket broadcasts."""

    _instance: Optional["ArenaManager"] = None

    def __init__(self) -> None:
        self.rooms: dict[str, ArenaRoom] = {}

    @classmethod
    def get(cls) -> "ArenaManager":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def create_room(
        self,
        quiz_engine: QuizAndGraderEngine,
        host_name: str,
        title: str,
        topic: str = "All",
        difficulty: str = "medium",
        num_questions: int = 5,
        seconds_per_question: int = 25,
        bot_count: int = 2,
    ) -> tuple[ArenaRoom, ArenaPlayer]:
        questions = quiz_engine.generate_mcq_quiz(
            topic=topic, num_questions=num_questions, difficulty=difficulty
        )
        if not questions:
            raise ValueError("Not enough indexed study material to generate arena questions.")

        code = _generate_room_code()
        while code in self.rooms:
            code = _generate_room_code()

        host_id = f"p-{secrets.token_hex(4)}"
        host_player = ArenaPlayer(
            player_id=host_id,
            name=host_name.strip() or "Host Student",
            avatar=random.choice(AVATAR_POOL),
            is_host=True,
        )
        room = ArenaRoom(
            room_code=code,
            title=title.strip() or f"{topic} Battle",
            topic=topic,
            difficulty=difficulty,
            seconds_per_question=max(10, min(60, seconds_per_question)),
            questions=questions,
            host_id=host_id,
        )
        room.players[host_id] = host_player

        # Add optional AI challenger bots
        for idx in range(max(0, min(3, bot_count))):
            profile = BOT_PROFILES[idx]
            bot_id = f"bot-{idx + 1}-{secrets.token_hex(2)}"
            room.players[bot_id] = ArenaPlayer(
                player_id=bot_id,
                name=profile["name"],
                avatar=profile["avatar"],
                is_host=False,
                is_bot=True,
                bot_accuracy=profile["accuracy"],
            )

        self.rooms[code] = room
        logger.info("Created Quiz Arena room %s (%d questions, %d bots).", code, len(questions), bot_count)
        return room, host_player

    def get_room(self, room_code: str) -> Optional[ArenaRoom]:
        return self.rooms.get(room_code.strip().upper())

    def list_public_rooms(self) -> list[dict[str, Any]]:
        rooms = [r for r in self.rooms.values() if r.status != "finished"]
        rooms.sort(key=lambda r: r.created_at, reverse=True)
        return [
            {
                "room_code": r.room_code,
                "title": r.title,
                "topic": r.topic,
                "difficulty": r.difficulty,
                "status": r.status,
                "players_count": len(r.players),
                "total_questions": len(r.questions),
            }
            for r in rooms[:12]
        ]

    def join_room(self, room_code: str, player_name: str, player_id: Optional[str] = None) -> tuple[ArenaRoom, ArenaPlayer]:
        room = self.get_room(room_code)
        if not room:
            raise KeyError(f"Arena room '{room_code}' not found.")

        if player_id and player_id in room.players:
            p = room.players[player_id]
            p.connected = True
            return room, p

        clean_name = (player_name or "Student").strip()[:32]
        existing_names = {p.name.lower() for p in room.players.values()}
        if clean_name.lower() in existing_names:
            suffix = "".join(random.choices(string.digits, k=2))
            clean_name = f"{clean_name[:28]}_{suffix}"

        pid = f"p-{secrets.token_hex(4)}"
        player = ArenaPlayer(
            player_id=pid,
            name=clean_name,
            avatar=random.choice(AVATAR_POOL),
            is_host=False,
        )
        room.players[pid] = player
        return room, player

    async def connect_ws(self, room_code: str, player_id: str, ws: WebSocket) -> None:
        await ws.accept()
        room = self.get_room(room_code)
        if not room:
            await ws.close(code=4004)
            return
        room.sockets.setdefault(player_id, set()).add(ws)
        if player_id in room.players:
            room.players[player_id].connected = True
        await self.broadcast_state(room)

    def disconnect_ws(self, room_code: str, player_id: str, ws: WebSocket) -> None:
        room = self.get_room(room_code)
        if not room:
            return
        if player_id in room.sockets:
            room.sockets[player_id].discard(ws)
            if not room.sockets[player_id] and player_id in room.players:
                room.players[player_id].connected = False

    async def broadcast_state(self, room: ArenaRoom) -> None:
        payload = {"type": "state", "arena": room.snapshot()}
        dead: list[tuple[str, WebSocket]] = []
        for pid, conns in list(room.sockets.items()):
            for ws in list(conns):
                try:
                    await ws.send_json(payload)
                except Exception:
                    dead.append((pid, ws))
        for pid, ws in dead:
            room.sockets.get(pid, set()).discard(ws)

    def _cancel_timer(self, room: ArenaRoom) -> None:
        if room.timer_task and not room.timer_task.done():
            room.timer_task.cancel()
        room.timer_task = None

    async def start_match(self, room_code: str, player_id: str) -> ArenaRoom:
        room = self.get_room(room_code)
        if not room:
            raise KeyError("Room not found.")
        if room.host_id != player_id:
            raise PermissionError("Only the room host can start the match.")
        if room.status != "lobby":
            return room
        await self._advance_to_question(room, 0)
        return room

    async def next_step(self, room_code: str, player_id: str) -> ArenaRoom:
        room = self.get_room(room_code)
        if not room:
            raise KeyError("Room not found.")
        if room.host_id != player_id:
            raise PermissionError("Only the host can advance rounds.")

        if room.status == "question":
            await self._finalize_round(room)
            return room

        if room.status == "reveal":
            next_idx = room.current_index + 1
            if next_idx >= len(room.questions):
                await self._finish_match(room)
            else:
                await self._advance_to_question(room, next_idx)
        return room

    async def _advance_to_question(self, room: ArenaRoom, idx: int) -> None:
        self._cancel_timer(room)
        room.current_index = idx
        room.status = "question"
        room.round_reveal = None
        room.question_started_at = time.time()
        for p in room.players.values():
            p.current_answer = None
            p.last_points_earned = 0

        # Simulate AI Challenger Bot answers right away with realistic speed/accuracy
        q = room.questions[idx]
        correct = q["correct_answer"]
        wrong_opts = [o for o in q["options"] if o != correct]
        for p in room.players.values():
            if p.is_bot:
                will_be_correct = random.random() < p.bot_accuracy
                p.current_answer = correct if will_be_correct else random.choice(wrong_opts or q["options"])
                p.answered_count += 1
                self._score_player_for_round(p, correct, remaining_ratio=random.uniform(0.3, 0.8))

        await self.broadcast_state(room)
        room.timer_task = asyncio.create_task(self._round_countdown(room, idx))

    async def _round_countdown(self, room: ArenaRoom, expected_idx: int) -> None:
        try:
            await asyncio.sleep(room.seconds_per_question)
            if room.status == "question" and room.current_index == expected_idx:
                await self._finalize_round(room)
        except asyncio.CancelledError:
            return

    @staticmethod
    def _score_player_for_round(player: ArenaPlayer, correct_answer: str, remaining_ratio: float) -> None:
        is_correct = (player.current_answer or "").strip().lower() == correct_answer.strip().lower()
        if is_correct:
            player.correct_count += 1
            player.streak += 1
            player.best_streak = max(player.best_streak, player.streak)
            speed_bonus = int(round(max(0.0, min(1.0, remaining_ratio)) * 50))
            streak_bonus = min(60, (player.streak - 1) * 20)
            pts = 100 + speed_bonus + streak_bonus
            player.score += pts
            player.last_points_earned = pts
        else:
            player.streak = 0
            player.last_points_earned = 0

    async def submit_answer(self, room_code: str, player_id: str, selected_answer: str) -> ArenaRoom:
        room = self.get_room(room_code)
        if not room:
            raise KeyError("Room not found.")
        if room.status != "question":
            raise ValueError("No active question right now.")
        player = room.players.get(player_id)
        if not player:
            raise KeyError("Player not in this room.")
        if player.current_answer is not None:
            return room

        q = room.questions[room.current_index]
        elapsed = time.time() - room.question_started_at
        remaining_ratio = max(0.0, (room.seconds_per_question - elapsed) / max(1, room.seconds_per_question))

        player.current_answer = selected_answer
        player.answered_count += 1
        self._score_player_for_round(player, q["correct_answer"], remaining_ratio)

        # If all human players have answered, end round early!
        humans = [p for p in room.players.values() if not p.is_bot]
        if humans and all(p.current_answer is not None for p in humans):
            await self._finalize_round(room)
        else:
            await self.broadcast_state(room)
        return room

    async def _finalize_round(self, room: ArenaRoom) -> None:
        self._cancel_timer(room)
        if room.status != "question":
            return

        q = room.questions[room.current_index]
        correct = q["correct_answer"]

        # Mark unanswered humans as streak=0
        for p in room.players.values():
            if p.current_answer is None:
                p.streak = 0
                p.last_points_earned = 0

        option_votes = {opt: 0 for opt in q["options"]}
        correct_players = 0
        for p in room.players.values():
            if p.current_answer in option_votes:
                option_votes[p.current_answer] += 1
            if (p.current_answer or "").strip().lower() == correct.strip().lower():
                correct_players += 1

        total_players = max(1, len(room.players))
        q_acc = round((correct_players / total_players) * 100.0, 1)

        room.question_stats.append(
            {
                "index": room.current_index + 1,
                "question": q["question"],
                "correct_answer": correct,
                "accuracy": q_acc,
                "topic": q.get("topic", room.topic),
            }
        )
        room.round_reveal = {
            "correct_answer": correct,
            "explanation": q.get("explanation", ""),
            "option_votes": option_votes,
            "class_accuracy": q_acc,
        }
        room.status = "reveal"
        await self.broadcast_state(room)

    async def _finish_match(self, room: ArenaRoom) -> None:
        self._cancel_timer(room)
        room.status = "finished"
        if not room.saved_to_db:
            room.saved_to_db = True
            lb = room.leaderboard()
            winner = lb[0] if lb else {"name": "Student", "score": 0}
            total_possible = max(1, len(room.players) * len(room.questions))
            total_correct = sum(p.correct_count for p in room.players.values())
            class_acc = round((total_correct / total_possible) * 100.0, 1)

            db = SessionLocal()
            try:
                crud.save_arena_match(
                    db=db,
                    room_code=room.room_code,
                    title=room.title,
                    topic=room.topic,
                    difficulty=room.difficulty,
                    participants_count=len(room.players),
                    winner_name=winner["name"],
                    winner_score=winner["score"],
                    class_accuracy=class_acc,
                    leaderboard=lb,
                )
                student = crud.get_or_create_student(db)
                crud.update_student_profile(db, student, add_xp=30)
            except Exception as exc:
                logger.warning("Could not persist Arena match: %s", exc)
            finally:
                db.close()

        await self.broadcast_state(room)
