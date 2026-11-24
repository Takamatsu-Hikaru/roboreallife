"""Run locally with Pillow, PyYAML, NumPy and a licensed CJK font (see README)."""

from cartons import STOCK, carton
from fixtures import basket, room, shelf

if __name__ == "__main__":
    for index, stock in enumerate(STOCK, 1):
        carton(index,stock)
    shelf()
    basket()
    room()
