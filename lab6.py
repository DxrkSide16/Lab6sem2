import time
import pickle
import csv
import json
from enum import Enum


class RoomStatus(Enum):
    AVAILABLE = "Доступний"
    OCCUPIED  = "Зайнятий"
    CLEANING  = "Прибирання"


class Room:
    def __init__(self, room_number: str, base_price: float,
                 status: RoomStatus = RoomStatus.AVAILABLE):
        self.room_number   = room_number
        self.base_price    = base_price
        self.status        = status
        self._booking_time = None

    @property
    def base_price(self) -> float:
        return self._base_price

    @base_price.setter
    def base_price(self, value: float):
        if value < 0:
            raise ValueError("Ціна за номер не може бути від'ємною")
        self._base_price = value

    def calculate_total_price(self, days: int) -> float:
        return self._base_price * days

    def get_info(self) -> str:
        return (f"[{self.room_number}] Стандартна ціна: {self._base_price}, "
                f"Статус: {self.status.value}")

    def __str__(self) -> str:
        return f"Номер {self.room_number} | {self._base_price} грн/ніч | {self.status.value}"

    def __repr__(self) -> str:
        return (f"Room(room_number='{self.room_number}', "
                f"base_price={self._base_price}, status={self.status})")

    def __add__(self, other):
        if isinstance(other, Room):
            return self._base_price + other._base_price
        if isinstance(other, (int, float)):
            return self._base_price + other
        raise TypeError("Можна додавати лише Room або число")

    def __lt__(self, other) -> bool:
        if not isinstance(other, Room):
            raise TypeError("Порівнювати можна лише об'єкти Room")
        return self._base_price < other._base_price

    def __eq__(self, other) -> bool:
        if not isinstance(other, Room):
            return False
        return self.room_number == other.room_number

    def __enter__(self):
        print(f"\n[Бронювання] Номер {self.room_number} зарезервовано...")
        self.status        = RoomStatus.OCCUPIED
        self._booking_time = time.time()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        elapsed = time.time() - self._booking_time
        if exc_type:
            print(f"[Скасування] Помилка: {exc_val}. Номер звільнено на прибирання.")
            self.status = RoomStatus.CLEANING
        else:
            print(f"[Завершення] Бронювання закрито за {elapsed:.2f} с.")
            self.status = RoomStatus.CLEANING
        self._booking_time = None
        return False


class StandardRoom(Room):
    def __init__(self, room_number: str, base_price: float, has_window: bool,
                 status: RoomStatus = RoomStatus.AVAILABLE):
        super().__init__(room_number, base_price, status)
        self.has_window = has_window

    def calculate_total_price(self, days: int) -> float:
        return self._base_price * days

    def get_info(self) -> str:
        window = "З вікном" if self.has_window else "Без вікна"
        return (f"[{self.room_number}] Standard ({window}). "
                f"Ціна: {self.calculate_total_price(1)} грн. Статус: {self.status.value}")

    def __str__(self) -> str:
        window = "з вікном" if self.has_window else "без вікна"
        return (f"Стандарт {self.room_number} ({window}) "
                f"| {self._base_price} грн/ніч | {self.status.value}")

    def __repr__(self) -> str:
        return (f"StandardRoom(room_number='{self.room_number}', "
                f"base_price={self._base_price}, has_window={self.has_window}, "
                f"status={self.status})")


class Suite(Room):
    def __init__(self, room_number: str, base_price: float, rooms_count: int,
                 status: RoomStatus = RoomStatus.AVAILABLE):
        super().__init__(room_number, base_price, status)
        self.rooms_count = rooms_count

    def calculate_total_price(self, days: int) -> float:
        return self._base_price * 1.5 * days

    def get_info(self) -> str:
        return (f"[{self.room_number}] Suite ({self.rooms_count} кімн.). "
                f"Ціна: {self.calculate_total_price(1)} грн. Статус: {self.status.value}")

    def __str__(self) -> str:
        return (f"Люкс {self.room_number} ({self.rooms_count} кімн.) "
                f"| {self._base_price} грн/ніч | {self.status.value}")

    def __repr__(self) -> str:
        return (f"Suite(room_number='{self.room_number}', "
                f"base_price={self._base_price}, rooms_count={self.rooms_count}, "
                f"status={self.status})")


class BookingPriceCalculator:
    def __init__(self, season_factor: float):
        if season_factor <= 0:
            raise ValueError("Сезонний коефіцієнт має бути > 0")
        self.season_factor     = season_factor
        self.calculations_made = 0
        self.total_revenue     = 0.0

    def __call__(self, room: Room, days: int) -> float:
        if days <= 0:
            raise ValueError("Кількість днів має бути > 0")
        total = room.calculate_total_price(days) * self.season_factor
        self.calculations_made += 1
        self.total_revenue     += total
        return total


class AvailableRoomIterator:
    def __init__(self, rooms: list):
        self._rooms = rooms
        self._index = 0

    def __iter__(self):
        return self

    def __next__(self):
        while self._index < len(self._rooms):
            room = self._rooms[self._index]
            self._index += 1
            if room.status == RoomStatus.AVAILABLE:
                return room
        raise StopIteration


# ── МЕНЕДЖЕР З ПЕРСИСТЕНТНІСТЮ ────────────────────────────────────────────────

class Hotel:
    def __init__(self, name: str):
        self.name       = name
        self._rooms     = []
        self.calculator = BookingPriceCalculator(season_factor=1.0)
        self.config     = {}

    def add_room(self, room: Room):
        max_rooms = self.config.get("max_rooms", 100)
        if len(self._rooms) >= max_rooms:
            raise ValueError(f"Готель заповнений: ліміт {max_rooms} номерів")
        self._rooms.append(room)

    def __getitem__(self, room_number: str):
        for room in self._rooms:
            if room.room_number == room_number:
                return room
        raise KeyError(f"Номер {room_number} не знайдено")

    def __iter__(self):
        return AvailableRoomIterator(self._rooms)

    def rooms_by_page(self, page_size: int):
        for i in range(0, len(self._rooms), page_size):
            yield self._rooms[i:i + page_size]

    def show_all(self):
        for room in self._rooms:
            print(room.get_info())

    # ── 1. JSON — зовнішні налаштування ──────────────────────────────────────

    def load_config(self, filepath: str = "config.json"):
        with open(filepath, "r", encoding="utf-8") as f:
            self.config = json.load(f)
        hotel_name = self.config.get("hotel_name", self.name)
        max_rooms  = self.config.get("max_rooms", 100)
        print(f"[Config] Завантажено: готель «{hotel_name}», ліміт номерів: {max_rooms}")

    # ── 2. PICKLE — збереження/відновлення стану ─────────────────────────────

    def save_state(self, filepath: str = "hotel_state.pkl"):
        with open(filepath, "wb") as f:
            pickle.dump(self._rooms, f)
        print(f"[Pickle] Стан системи збережено: {len(self._rooms)} номерів → {filepath}")

    def load_state(self, filepath: str = "hotel_state.pkl"):
        try:
            with open(filepath, "rb") as f:
                self._rooms = pickle.load(f)
            print(f"[Pickle] Відновлено {len(self._rooms)} номерів з {filepath}")
        except FileNotFoundError:
            print(f"[Pickle] Файл {filepath} не знайдено. Починаємо з порожньої бази.")

    # ── 3. CSV — табличний звіт ───────────────────────────────────────────────

    def export_report(self, filepath: str = "rooms_report.csv"):
        with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f, delimiter="\t")
            writer.writerow(["Номер", "Тип", "Ціна (грн/ніч)", "Статус", "Ціна за 1 добу (грн)"])
            for room in self._rooms:
                if isinstance(room, Suite):
                    room_type = "Suite"
                elif isinstance(room, StandardRoom):
                    room_type = "Standard"
                else:
                    room_type = "Room"
                writer.writerow([
                    room.room_number,
                    room_type,
                    room.base_price,
                    room.status.value,
                    room.calculate_total_price(1),
                ])
        print(f"[CSV] Звіт експортовано: {len(self._rooms)} рядків → {filepath}")


# ── ДЕМОНСТРАЦІЯ ──────────────────────────────────────────────────────────────

if __name__ == "__main__":

    # Крок A: створення та збереження конфігурації
    config_data = {
        "hotel_name": "Grand Palace",
        "max_rooms": 50,
        "currency": "UAH",
        "season_factor": 1.2
    }
    with open("config.json", "w", encoding="utf-8") as f:
        json.dump(config_data, f, ensure_ascii=False, indent=2)
    print("[Setup] Файл config.json створено.")

    # Крок Б: ініціалізація готелю та завантаження конфігу
    hotel = Hotel("Default")
    hotel.load_config("config.json")

    hotel.calculator = BookingPriceCalculator(
        season_factor=hotel.config.get("season_factor", 1.0)
    )

    # Крок В: додавання номерів
    r1 = StandardRoom("101A", 1000.0, has_window=True)
    r2 = Suite("201B", 2000.0, rooms_count=2, status=RoomStatus.OCCUPIED)
    r3 = StandardRoom("102A", 1200.0, has_window=False)
    r4 = StandardRoom("103B", 900.0,  has_window=True,  status=RoomStatus.CLEANING)
    r5 = Suite("301C", 3000.0, rooms_count=3)

    for room in [r1, r2, r3, r4, r5]:
        hotel.add_room(room)

    print("\n--- Стан до збереження ---")
    hotel.show_all()

    # Крок Г: збереження стану через pickle
    hotel.save_state("hotel_state.pkl")

    # Крок Д: експорт CSV-звіту
    hotel.export_report("rooms_report.csv")

    # Крок Е: симуляція перезапуску — новий об'єкт без даних
    print("\n--- Симуляція перезапуску програми ---")
    hotel2 = Hotel("Default")
    hotel2.load_config("config.json")
    print(f"Номерів до відновлення: {len(hotel2._rooms)}")

    # Крок Є: відновлення стану з pickle
    hotel2.load_state("hotel_state.pkl")
    print(f"Номерів після відновлення: {len(hotel2._rooms)}")

    print("\n--- Стан після відновлення ---")
    hotel2.show_all()

    # Перевірка типів після десеріалізації
    print("\n--- Перевірка збережених типів ---")
    for room in hotel2._rooms:
        print(f"  {room.room_number}: {type(room).__name__} | {room.status.value}")

    # Крок Ж: вивід CSV-файлу
    print("\n--- Вміст CSV-звіту ---")
    with open("rooms_report.csv", "r", encoding="utf-8-sig") as f:
        print(f.read())

    # Крок З: ліміт номерів із конфігу
    print("--- Тест ліміту з config.json ---")
    hotel3 = Hotel("Small")
    hotel3.config["max_rooms"] = 2
    hotel3.add_room(StandardRoom("001", 500.0, has_window=True))
    hotel3.add_room(StandardRoom("002", 600.0, has_window=False))
    try:
        hotel3.add_room(StandardRoom("003", 700.0, has_window=True))
    except ValueError as e:
        print(f"Спрацювала валідація: {e}")
