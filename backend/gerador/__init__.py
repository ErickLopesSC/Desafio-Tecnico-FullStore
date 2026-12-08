"""Gerador de escala com o solver CP-SAT do Google OR-Tools (nível 3: folgas automáticas).

O modelo segue a skill regras-escala, seção 6. Depende do pacote ortools (backend/requirements.txt).
"""

from .cpsat import Resultado, gerar

__all__ = ["Resultado", "gerar"]
