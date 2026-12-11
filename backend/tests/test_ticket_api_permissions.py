"""工单 API 权限依赖回归。"""

from app.core.dependencies import AuthPermission
from app.modules.system.ticket.controller import TicketRouter

EXPECTED = {
    ("/ticket/stats", "GET"): "module_system:ticket:query",
    ("/ticket/list", "GET"): "module_system:ticket:query",
    ("/ticket/detail/{id}", "GET"): "module_system:ticket:query",
    ("/ticket/create", "POST"): "module_system:ticket:create",
    ("/ticket/update/{id}", "PUT"): "module_system:ticket:update",
    ("/ticket/batch", "PUT"): "module_system:ticket:update",
    ("/ticket/delete", "DELETE"): "module_system:ticket:delete",
    ("/ticket/export", "POST"): "module_system:ticket:export",
    ("/ticket/{ticket_id}/comments", "GET"): "module_system:ticket:query",
    ("/ticket/{ticket_id}/comments", "POST"): "module_system:ticket:comment",
}


def _route_permissions() -> dict[tuple[str, str], set[str]]:
    result: dict[tuple[str, str], set[str]] = {}
    for route in TicketRouter.routes:
        for method in route.methods or ():
            perms: set[str] = set()
            for dependency in route.dependant.dependencies:
                call = getattr(dependency, "call", None)
                if isinstance(call, AuthPermission):
                    perms.update(call.permissions)
            result[(route.path, method)] = perms
    return result


def test_ticket_routes_have_expected_permissions() -> None:
    actual = _route_permissions()
    for key, permission in EXPECTED.items():
        assert permission in actual.get(key, set()), f"{key} 缺少权限 {permission}"
