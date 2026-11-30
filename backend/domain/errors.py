"""Errors raised by the business logic. The API layer turns them into responses."""


class DomainError(Exception):
    message = "The request could not be completed."

    def __init__(self):
        super().__init__(self.message)


class InvalidRepoURL(DomainError):
    message = "Invalid or private GitHub repository URL."


class RepoNotFound(DomainError):
    message = "Repository ID not found."


class RepoNotReady(DomainError):
    message = "Repository is not ready for questions."
