from abc import ABC, abstractmethod
from flask import Blueprint


class BaseRoutes(ABC):
    """Parent of all route classes: creates the blueprint, children connect the URLs."""

    def __init__(self, name, import_name, controller):
        self.bp = Blueprint(name, import_name)
        self.controller = controller

    @abstractmethod
    def registerBlueprint(self):
        """Connect URLs to controller methods and return the blueprint."""
