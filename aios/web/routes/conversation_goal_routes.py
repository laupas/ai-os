from aiohttp import web

from aios.entities.conversations.conversation import Conversation
from aios.entities.goals.goal import Goal
from aios.entities.users.permission import Permission
from aios.goals.goal_access import GoalAccess
from aios.goals.goal_actor import GoalActor
from aios.goals.goal_book import GoalBook
from aios.storage.collection import Collection
from aios.web.conversation_goal_request import ConversationGoalRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class ConversationGoalRoutes(WebRoutes):
    """Attaches a conversation to a goal later, or takes it off one.

    Only a participant does (as only a participant shares it), and only with goals
    they may change (`GoalAccess`): the goal they take it off as well as the one
    they put it on. Both goals' logs record it.
    """

    def __init__(
        self,
        conversations: Collection[Conversation],
        goals: Collection[Goal],
        book: GoalBook,
        access: GoalAccess,
    ) -> None:
        self._conversations = conversations
        self._goals = goals
        self._book = book
        self._access = access

    def register(self, app: web.Application) -> None:
        app.router.add_put("/api/conversations/{id}/goal", self._attach)

    async def _attach(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        conversation = self._conversations.get(request.match_info["id"])
        admin = caller.can(Permission.ADMINISTER)
        if conversation is None or not (admin or conversation.readable_by(caller.user)):
            raise web.HTTPNotFound(text="no such conversation")
        if not (admin or caller.user.id in conversation.participants):
            raise web.HTTPForbidden(text="only those who take part in it attach it to a goal")
        body = await RequestBody.parse(request, ConversationGoalRequest)
        for goal_id in {conversation.goal_id, body.goal_id} - {None}:
            goal = self._goals.get(goal_id)
            if goal_id == body.goal_id and (goal is None or not self._access.sees(caller, goal)):
                raise web.HTTPNotFound(text="no such goal")
            if goal is not None and not self._access.changes(caller, goal):
                raise web.HTTPForbidden(text=f"you may not change the goal {goal.title}")
        await self._book.attach(conversation.id, body.goal_id, GoalActor(author=caller.user.id))
        return web.json_response({"goal_id": body.goal_id})
