from abc import ABC, abstractmethod


# Base Strategy Class
class BaseStrategy(ABC):
    def __init__(self, df):
        self.df = df

    # Abstract method that needs to be implemented in each strategy
    @abstractmethod
    def generate_signals(self):
        pass
