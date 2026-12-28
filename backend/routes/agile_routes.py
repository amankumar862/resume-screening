from flask import Blueprint, g, jsonify, request

from middleware.auth_guard import require_role
from schemas.agile_schema import (
    ItemCreateRequest,
    ItemUpdateRequest,
    MemberRequest,
    ReorderRequest,
    RetroRequest,
    SprintCompleteRequest,
    SprintRequest,
    StandupRequest,
)
from services import agile_service as agile

agile_bp = Blueprint("agile", __name__, url_prefix="/api/agile")
team_only = require_role("admin", "faculty")


def _body(schema):
    return schema.model_validate(request.get_json(silent=True) or {})


@agile_bp.get("/workspace")
@team_only
def workspace():
    return jsonify(agile.get_workspace()), 200


@agile_bp.post("/members")
@team_only
def create_member():
    return jsonify(agile.add_member(_body(MemberRequest))), 201


@agile_bp.delete("/members/<int:member_id>")
@team_only
def delete_member(member_id: int):
    return jsonify(agile.remove_member(member_id)), 200


@agile_bp.post("/items")
@team_only
def create_item():
    return jsonify(agile.create_item(_body(ItemCreateRequest))), 201


@agile_bp.post("/items/import-project-backlog")
@team_only
def import_backlog():
    return jsonify(agile.import_project_backlog()), 201


@agile_bp.put("/items/order")
@team_only
def reorder():
    return jsonify(agile.reorder_items(_body(ReorderRequest).ordered_ids)), 200


@agile_bp.patch("/items/<int:item_id>")
@team_only
def update_item(item_id: int):
    return jsonify(agile.update_item(item_id, _body(ItemUpdateRequest))), 200


@agile_bp.delete("/items/<int:item_id>")
@team_only
def delete_item(item_id: int):
    return jsonify(agile.delete_item(item_id)), 200


@agile_bp.post("/sprints")
@team_only
def create_sprint():
    return jsonify(agile.create_sprint(_body(SprintRequest))), 201


@agile_bp.put("/sprints/<int:sprint_id>")
@team_only
def update_sprint(sprint_id: int):
    return jsonify(agile.update_sprint(sprint_id, _body(SprintRequest))), 200


@agile_bp.delete("/sprints/<int:sprint_id>")
@team_only
def delete_sprint(sprint_id: int):
    return jsonify(agile.delete_sprint(sprint_id)), 200


@agile_bp.post("/sprints/<int:sprint_id>/start")
@team_only
def start_sprint(sprint_id: int):
    return jsonify(agile.start_sprint(g.current_user_id, sprint_id)), 200


@agile_bp.post("/sprints/<int:sprint_id>/complete")
@team_only
def complete_sprint(sprint_id: int):
    payload = _body(SprintCompleteRequest)
    return jsonify(agile.complete_sprint(g.current_user_id, sprint_id, payload.move_unfinished_to)), 200


@agile_bp.put("/standups")
@team_only
def save_standup():
    return jsonify(agile.save_standup(_body(StandupRequest))), 200


@agile_bp.post("/retro")
@team_only
def create_retro_note():
    return jsonify(agile.add_retro_note(_body(RetroRequest))), 201


@agile_bp.post("/retro/<int:note_id>/vote")
@team_only
def vote_retro_note(note_id: int):
    return jsonify(agile.vote_retro_note(note_id)), 200


@agile_bp.post("/retro/<int:note_id>/to-backlog")
@team_only
def retro_to_backlog(note_id: int):
    return jsonify(agile.retro_note_to_backlog(note_id)), 201


@agile_bp.delete("/retro/<int:note_id>")
@team_only
def delete_retro_note(note_id: int):
    return jsonify(agile.delete_retro_note(note_id)), 200
