"""Custom exceptions for PersonaDock"""


class PersonaDockError(Exception):
    """Base exception for all PersonaDock errors"""
    pass


class OllamaConnectionError(PersonaDockError):
    """Raised when cannot connect to Ollama"""
    pass


class OllamaAPIError(PersonaDockError):
    """Raised when Ollama API returns an error"""
    pass


class PersonaNotFoundError(PersonaDockError):
    """Raised when a persona cannot be found"""
    pass


class PersonaValidationError(PersonaDockError):
    """Raised when persona format validation fails"""
    pass


class ConversationNotFoundError(PersonaDockError):
    """Raised when a conversation cannot be found"""
    pass


class DatabaseError(PersonaDockError):
    """Raised when database operation fails"""
    pass
