"""Authentication and authorization model: users, groups, document permissions."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    user_id: str
    groups: frozenset[str]


@dataclass(frozen=True)
class Document:
    doc_id: str
    title: str
    allowed_groups: frozenset[str]


class AuthModel:
    """Maps users to groups and documents to allowed groups."""

    def __init__(self):
        self._users: dict[str, User] = {}
        self._documents: dict[str, Document] = {}

    def add_user(self, user_id: str, groups: list[str]) -> None:
        self._users[user_id] = User(user_id, frozenset(groups))

    def add_document(self, doc_id: str, title: str, allowed_groups: list[str]) -> None:
        self._documents[doc_id] = Document(doc_id, title, frozenset(allowed_groups))

    def user_groups(self, user_id: str) -> frozenset[str]:
        user = self._users.get(user_id)
        return user.groups if user else frozenset()

    def doc_allowed_groups(self, doc_id: str) -> frozenset[str]:
        doc = self._documents.get(doc_id)
        return doc.allowed_groups if doc else frozenset()

    def user_can_read(self, user_id: str, doc_id: str) -> bool:
        """True if the user belongs to at least one group allowed to read the document."""
        user_groups = self.user_groups(user_id)
        doc_groups = self.doc_allowed_groups(doc_id)
        return bool(user_groups & doc_groups)

    def allowed_doc_ids(self, user_id: str) -> frozenset[str]:
        """All document IDs the user is allowed to read."""
        user_groups = self.user_groups(user_id)
        return frozenset(
            doc_id for doc_id, doc in self._documents.items() if user_groups & doc.allowed_groups
        )
