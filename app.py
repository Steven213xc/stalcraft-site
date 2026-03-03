# clan_and_stats_combined.py
from flask import Flask, render_template, request, jsonify, session
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import requests
import time
import json
import threading
import schedule
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here'
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# ==================== КОНФИГУРАЦИЯ ====================
CLIENT_ID = "1574"
CLIENT_SECRET = "qERkYedxJCkowGPAoKDyaFuPxgzGhundewePDmwO"
BASE_URL = "https://eapi.stalcraft.net"
DATA_FILE = "clan_scans_data.json"  # Файл для сохранения данных клана

# Расписание матчей (время МСК)
MATCH_SCHEDULE = [
    {
        "match": 1,
        "scan1": "21:00",
        "scan2": "21:28",
        "duration": 28,
        "name": "Матч 1 (21:00-21:28)"
    },
    {
        "match": 2,
        "scan1": "21:30",
        "scan2": "21:58",
        "duration": 28,
        "name": "Матч 2 (21:30-21:58)"
    },
    {
        "match": 3,
        "scan1": "22:00",
        "scan2": "22:28",
        "duration": 28,
        "name": "Матч 3 (22:00-22:28)"
    }
]

# ПОЛНЫЙ МАППИНГ ID -> (категория, название, формат)
STAT_MAPPING = {
    # Survival - Основное
    "kil": ("Survival", "Убито игроков", "int"),
    "dea": ("Survival", "Смертей", "int"),
    "ast": ("Survival", "Помощь в убийстве", "int"),
    "max-kil-ser": ("Survival", "Максимальная серия убийств", "int"),
    "exp-kil": ("Survival", "Взорвано игроков", "int"),
    "kni-kil": ("Survival", "Зарезано игроков", "int"),
    "bul-dea": ("Survival", "Смертей от пуль", "int"),
    "col-dea": ("Survival", "Смертей от холодного оружия", "int"),
    "exp-dea": ("Survival", "Смертей от взрывов", "int"),
    "fal-dea": ("Survival", "Смертей от падения", "int"),
    "rad-dea": ("Survival", "Смертей от заражения", "int"),
    "ble-to-dea": ("Survival", "Смертей от кровопотери", "int"),
    "suicides": ("Survival", "Самоубийств", "int"),
    # Аномалии
    "ano-dea": ("Survival", "Смертей от аномалий", "int"),
    "fun-ano-dea": ("Survival", "Смертей от «Омута»", "int"),
    "car-ano-dea": ("Survival", "Смертей от «Волчка»", "int"),
    "kis-ano-dea": ("Survival", "Смертей от «Холодца»", "int"),
    "tra-ano-dea": ("Survival", "Смертей от «Батута»", "int"),
    "lig-ano-dea": ("Survival", "Смертей от «Зажигалки»", "int"),
    "ste-ano-dea": ("Survival", "Смертей от «Чайника»", "int"),
    "ele-ano-dea": ("Survival", "Смертей от «Разряда»", "int"),
    "cir-ano-dea": ("Survival", "Смертей от «Пекла»", "int"),
    # Мутанты
    "mut-kil": ("Survival", "Убито мутантов", "int"),
    "mut-pse-kil": ("Survival", "Убито диких гончих", "int"),
    "mut-dog-kil": ("Survival", "Убито шавок", "int"),
    "mut-flsh-kil": ("Survival", "Убито хрюш", "int"),
    "mut-psi-kil": ("Survival", "Убито пси-гончих", "int"),
    "mut-boar-kil": ("Survival", "Убито кабанов", "int"),
    "mut-krv-kil": ("Survival", "Убито упырей", "int"),
    "mut-elp-kil": ("Survival", "Убито шнырей", "int"),
    "mut-gig-kil": ("Survival", "Убито буреломов", "int"),
    "mut-tush-kil": ("Survival", "Убито крыс", "int"),
    "mut-chi-kill": ("Survival", "Убито бестий", "int"),
    "npc-kil": ("Survival", "Убито NPC", "int"),
    # Combat
    "dam-dea-pla": ("Combat", "Нанесено урона игрокам", "float"),
    "dam-rec-pla": ("Combat", "Получено урона от игроков", "float"),
    "dam-dea-all": ("Combat", "Нанесено урона всего", "float"),
    "dam-rec-all": ("Combat", "Получено урона всего", "float"),
    "dam-exp": ("Combat", "Нанесено урона игрокам взрывами", "float"),
    "sho-fir": ("Combat", "Выстрелов произведено", "int"),
    "sho-hit": ("Combat", "Количество попаданий", "int"),
    "sho-hea": ("Combat", "Выстрелов в голову", "int"),
    "sho-bod": ("Combat", "Выстрелов в тело", "int"),
    "sho-lim": ("Combat", "Выстрелов в конечности", "int"),
    "gre-thr": ("Combat", "Гранат брошено", "int"),
    # Exploration
    "pla-tim": ("Exploration", "Времени в игре", "duration"),
    "par-tim": ("Exploration", "Времени в отряде", "duration"),
    "reg-tim": ("Exploration", "Пришел в Зону", "date"),
    "dis-on-foo": ("Exploration", "Преодолено пешком", "distance"),
    "dis-cra": ("Exploration", "Преодолено ползком", "distance"),
    "dis-sne": ("Exploration", "Преодолено крадучись", "distance"),
    "dis-air": ("Exploration", "Преодолено в полете (падении)", "distance"),
    "tpacks-distance": ("Exploration", "Преодолено с торговым рюкзаком", "distance"),
    "ach-gai": ("Exploration", "Достижений получено", "int"),
    "ach-points": ("Exploration", "Очков достижений", "int"),
    "med-sup-use": ("Exploration", "Медикаментов использовано", "int"),
    "foo-eat": ("Exploration", "Пищи съедено", "weight"),
    "art-col": ("Exploration", "Артефактов собрано", "int"),
    "scr-thr": ("Exploration", "Болтов брошено", "int"),
    "scn-cnt": ("Exploration", "Сканирований проведено", "int"),
    "sgn-fnd": ("Exploration", "Обнаружено сигналов", "int"),
    "mining-count": ("Exploration", "Тайников выкопано", "int"),
    "air-drops-hckd": ("Exploration", "Взломано сброшенных контейнеров", "int"),
    "que-fin": ("Exploration", "Заданий завершено", "int"),
    "cha-mes-sen": ("Exploration", "Сообщений в чат отправлено", "int"),
    "unit-ent": ("Exploration", "Вступлений в подразделения", "int"),
    # Economy
    "mon-gai-tra": ("Economy", "Заработано денег от продажи торговцам", "money"),
    "mon-gai-que": ("Economy", "Заработано денег с квестов", "money"),
    "mon-gai-dro": ("Economy", "Найдено денег", "money"),
    "max-mon-amo": ("Economy", "Наибольшее количество денег на счету", "money"),
    "ite-sol-tra": ("Economy", "Продано вещей торговцам", "int"),
    "ite-bou-tra": ("Economy", "Куплено вещей у торговцев", "int"),
    "tpacks-money": ("Economy", "Заработано денег на доставке посылок", "money"),
    "tpacks-money-w": ("Economy", "Потрачено денег на посылки", "money"),
    "tpacks-delivered": ("Economy", "Доставлено посылок", "int"),
    "wea-fix": ("Economy", "Отремонтировано оружия", "int"),
    "arm-fix": ("Economy", "Отремонтировано брони", "int"),
    "equ-upg": ("Economy", "Апгрейдов снаряжения", "int"),
    "suc-equ-upg": ("Economy", "Успешных апгрейдов снаряжения", "int"),
    "hid-wrk-crft": ("Economy", "Изделий создано на верстаке", "int"),
    "hid-lab-crft": ("Economy", "Изделий создано на лабораторном столе", "int"),
    "hid-ktch-crft": ("Economy", "Изделий создано на кухонном столе", "int"),
    "hid-enrg": ("Economy", "Сожжено энергии на создание изделий", "int"),
    "hid-plc": ("Economy", "Поставлено объектов в Убежище", "int"),
    "hid-mat-mon": ("Economy", "Потрачено ресурсов на создание изделий", "money"),
    # Session Modes
    "part-bf": ("Session Modes", "Проведено игр в режиме «Противостояние»", "int"),
    "kills-bf": ("Session Modes", "Убито игроков в режиме «Противостояние»", "int"),
    "deaths-bf": ("Session Modes", "Смертей в режиме «Противостояние»", "int"),
    "won-bf": ("Session Modes", "Побед в режиме «Противостояние»", "int"),
    "lost-bf": ("Session Modes", "Поражений в режиме «Противостояние»", "int"),
    "gg-won": ("Session Modes", "Побед в режиме «Гонка Вооружений»", "int"),
    "won-fights-equal": ("Session Modes", "Побед в поединках в равных условиях", "int"),
    "won-fights-personal": ("Session Modes", "Побед в поединках с личным снаряжением", "int"),
    "fights-part": ("Session Modes", "Участий в поединках", "int"),
    "earned-on-arenas": ("Session Modes", "Выиграно на ставках", "money"),
    # Operations
    "completed-ops": ("Session Modes", "Операций пройдено", "int"),
    "big-cleanup-completed-ops": ("Session Modes", "Операций \"Большая Уборка\" пройдено", "int"),
    "focus-completed-ops": ("Session Modes", "Операций \"Фокусировка\" пройдено", "int"),
    "kills-ops": ("Session Modes", "Противников убито в Операциях", "int"),
    "big-cleanup-max-key-ops": ("Session Modes", "Максимальный пройденный допуск Операции \"Большая Уборка\"", "int"),
    "focus-max-key-ops": ("Session Modes", "Максимальный пройденный допуск Операции \"Фокусировка\"", "int"),
    "incident-part": ("Session Modes", "Проведено операций с группой Костелевского", "int"),
    # Ability Stats
    "scout-powerful-shot-damage-ops": ("Session Modes", "Нанесено урона способностью \"Мощный выстрел\"", "float"),
    "scout-powerful-shot-max-damage-ops": (
    "Session Modes", "Максимальный урон способностью \"Мощный выстрел\"", "float"),
    "support-healed-ops": ("Session Modes", "Исцелено урона способностью \"Лечебные патроны\"", "float"),
    "support-grenades-used-ops": ("Session Modes", "Использований способности \"Лечебный состав\"", "int"),
    "tank-damage-delayed-ops": ("Session Modes", "Урона отложено способностью \"Отложенный урон\"", "float"),
    "tank-ultimate-max-damage-ops": ("Session Modes", "Максимальный урон способностью \"Тремор\"", "float"),
}


class CombinedStatsFetcher:
    def __init__(self):
        self.token = None
        self.token_expires = 0
        self.session = requests.Session()

        # Данные для клановой системы
        self.scans = {}  # Хранилище сканов {match_id: {player: {start: count, end: count, thrown: count}}}
        self.clan_members = []  # Список ников клана
        self.scanning_active = False
        self.current_match = 0

        # Загружаем сохраненные данные
        self.load_data()

    def save_data(self):
        """Сохраняет все данные клана в файл"""
        data = {
            "scans": self.scans,
            "clan_members": self.clan_members,
            "last_save": datetime.now().isoformat()
        }
        try:
            with open(DATA_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"💾 Данные клана сохранены в {DATA_FILE}")
        except Exception as e:
            print(f"❌ Ошибка сохранения: {e}")

    def load_data(self):
        """Загружает сохраненные данные клана из файла"""
        if os.path.exists(DATA_FILE):
            try:
                with open(DATA_FILE, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.scans = data.get("scans", {})
                    self.clan_members = data.get("clan_members", [])
                    last_save = data.get("last_save", "неизвестно")
                print(f"📂 Данные клана загружены из {DATA_FILE}")
                print(f"   • Последнее сохранение: {last_save}")
                print(f"   • Матчей в истории: {len(self.scans)}")
                print(f"   • Членов клана: {len(self.clan_members)}")
            except Exception as e:
                print(f"❌ Ошибка загрузки: {e}")
                self.scans = {}
                self.clan_members = []
        else:
            print("📂 Файл с данными клана не найден, начинаем с чистого листа")
            self.scans = {}
            self.clan_members = []

    def get_access_token(self) -> Optional[str]:
        """Получает токен доступа"""
        if self.token and time.time() < self.token_expires:
            return self.token

        try:
            response = self.session.post(
                "https://exbo.net/oauth/token",
                data={
                    "client_id": CLIENT_ID,
                    "client_secret": CLIENT_SECRET,
                    "grant_type": "client_credentials",
                    "scope": ""
                },
                timeout=10
            )

            if response.status_code == 200:
                data = response.json()
                self.token = data["access_token"]
                self.token_expires = time.time() + data.get("expires_in", 31536000) - 60
                self.session.headers.update({"Authorization": f"Bearer {self.token}"})
                return self.token
            else:
                return None
        except Exception as e:
            print(f"❌ Ошибка токена: {e}")
            return None

    def get_player_profile(self, player_name: str, region: str = "eu") -> Optional[Dict]:
        """Получает профиль игрока"""
        if not self.get_access_token():
            return None

        url = f"{BASE_URL}/{region}/character/by-name/{player_name}/profile"

        try:
            response = self.session.get(url, timeout=10)
            if response.status_code == 200:
                return response.json()
            return None
        except Exception as e:
            return None

    def find_player_region(self, player_name: str) -> Optional[str]:
        """Ищет игрока во всех регионах"""
        for region in ['eu', 'ru', 'us']:
            profile = self.get_player_profile(player_name, region)
            if profile:
                return region
            time.sleep(0.3)
        return None

    # ========== МЕТОДЫ ДЛЯ СТАТИСТИКИ ИГРОКА ==========
    def format_value(self, value, value_type: str) -> str:
        """Форматирует значение в зависимости от типа"""
        try:
            if value_type == "int":
                return f"{int(value):,}"
            elif value_type == "float":
                return f"{float(value):,.2f}"
            elif value_type == "money":
                return f"{int(value):,} ₽"
            elif value_type == "distance":
                km = float(value) / 100000
                return f"{km:,.2f} km"
            elif value_type == "weight":
                return f"{float(value):.2f} kg"
            elif value_type == "duration":
                seconds = int(value) / 1000
                hours = seconds // 3600
                minutes = (seconds % 3600) // 60
                secs = seconds % 60
                return f"{int(hours)}h {int(minutes)}m {int(secs)}s"
            elif value_type == "date":
                try:
                    dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
                    return dt.strftime("%d.%m.%Y %H:%M:%S")
                except:
                    return str(value)
            else:
                return str(value)
        except:
            return str(value)

    def get_player_full_stats(self, player_name: str, region: str = None) -> Optional[Dict]:
        """
        Получает полную статистику игрока (как в complete_stats_with_mapping.py)
        """
        # Если регион не указан, ищем автоматически
        if not region:
            region = self.find_player_region(player_name)
            if not region:
                return None
        else:
            # Проверяем, есть ли игрок в указанном регионе
            profile = self.get_player_profile(player_name, region)
            if not profile:
                return None

        profile = self.get_player_profile(player_name, region)
        if not profile:
            return None

        # Инициализируем категории
        categories = {
            "Survival": {},
            "Combat": {},
            "Exploration": {},
            "Economy": {},
            "Session Modes": {},
            "Other": {}
        }

        # Парсим статистику
        stats_array = profile.get("stats", [])
        for stat_item in stats_array:
            stat_id = stat_item.get("id", "unknown")
            stat_value = stat_item.get("value", {})

            # Извлекаем значение
            if isinstance(stat_value, dict):
                if "total" in stat_value:
                    value = stat_value["total"]
                elif "value" in stat_value:
                    value = stat_value["value"]
                elif "seconds" in stat_value:
                    value = stat_value["seconds"]
                else:
                    value = stat_value
            else:
                value = stat_value

            # Определяем категорию и название по маппингу
            if stat_id in STAT_MAPPING:
                category, display_name, value_type = STAT_MAPPING[stat_id]
                formatted_value = self.format_value(value, value_type)
                categories[category][display_name] = formatted_value
            else:
                categories["Other"][stat_id] = str(value)

        # Добавляем K/D Ratio
        kills = None
        deaths = None
        for name, value in categories["Survival"].items():
            if "Убито игроков" in name:
                kills = int(value.replace(",", "").split()[0]) if isinstance(value, str) else value
            elif "Смертей" in name and "от" not in name:
                deaths = int(value.replace(",", "").split()[0]) if isinstance(value, str) else value

        if kills and deaths and deaths > 0:
            kd = kills / deaths
            categories["Survival"]["K/D Ratio"] = f"{kd:.2f}"

        return {
            "player": player_name,
            "region": region,
            "categories": categories
        }

    def get_multiple_players_stats(self, players: List[str], region: str = None) -> List[Dict]:
        """Получает статистику для нескольких игроков"""
        results = []
        for player in players:
            stats = self.get_player_full_stats(player.strip(), region)
            if stats:
                results.append(stats)
            time.sleep(0.5)
        return results

    # ========== МЕТОДЫ ДЛЯ КЛАНОВОЙ СИСТЕМЫ ==========
    def get_grenade_count(self, player_name: str) -> Optional[int]:
        """
        Получает количество брошенных гранат для игрока
        """
        region = self.find_player_region(player_name)
        if not region:
            return None

        profile = self.get_player_profile(player_name, region)
        if not profile:
            return None

        stats_array = profile.get("stats", [])
        for stat in stats_array:
            stat_id = stat.get("id", "")
            if stat_id in ["gre-thr", "grenades_thrown"]:
                value = stat.get("value", {})
                if isinstance(value, dict):
                    return value.get("total", value.get("value", 0))
                return value

        return 0

    def scan_match(self, match_id: int, scan_type: str):
        """
        Сканирует количество гранат у всех членов клана
        scan_type: 'start' или 'end'
        """
        if not self.clan_members:
            return

        print(f"\n📡 Скан {scan_type} для матча {match_id} в {datetime.now().strftime('%H:%M:%S')}")

        match_key = f"match_{match_id}"
        if match_key not in self.scans:
            self.scans[match_key] = {}

        for player in self.clan_members:
            try:
                count = self.get_grenade_count(player)
                if count is not None:
                    if player not in self.scans[match_key]:
                        self.scans[match_key][player] = {}

                    self.scans[match_key][player][scan_type] = count
                    print(f"   ✅ {player}: {count} гранат")

                    socketio.emit('scan_update', {
                        'match': match_id,
                        'player': player,
                        'type': scan_type,
                        'count': count,
                        'time': datetime.now().strftime('%H:%M:%S')
                    })

                    self.save_data()
                else:
                    print(f"   ❌ {player}: не найден")

            except Exception as e:
                print(f"   ❌ {player}: ошибка {e}")

            time.sleep(0.5)

        if scan_type == 'end':
            self.calculate_match_stats(match_id)

    def calculate_match_stats(self, match_id: int):
        """Вычисляет статистику матча"""
        match_key = f"match_{match_id}"
        if match_key not in self.scans:
            return

        stats = []
        for player, data in self.scans[match_key].items():
            start = data.get('start', 0)
            end = data.get('end', 0)
            thrown = end - start

            self.scans[match_key][player]['thrown'] = max(0, thrown)

            if thrown > 0:
                stats.append({
                    'player': player,
                    'thrown': thrown
                })

        stats.sort(key=lambda x: x['thrown'], reverse=True)

        socketio.emit('match_results', {
            'match': match_id,
            'stats': stats,
            'time': datetime.now().strftime('%H:%M:%S')
        })

        print(f"\n📊 Результаты матча {match_id}:")
        for s in stats:
            print(f"   • {s['player']}: {s['thrown']} гранат")

        self.save_data()

    def scan_match_start(self, match_id: int):
        """Скан начала матча"""
        self.scan_match(match_id, 'start')

    def scan_match_end(self, match_id: int):
        """Скан конца матча"""
        self.scan_match(match_id, 'end')

    def start_scheduled_scans(self):
        """Запускает сканирование по расписанию"""
        self.scanning_active = True

        for match in MATCH_SCHEDULE:
            schedule.every().day.at(match['scan1']).do(
                self.scan_match_start, match['match']
            ).tag(f'match_{match["match"]}_start')

            schedule.every().day.at(match['scan2']).do(
                self.scan_match_end, match['match']
            ).tag(f'match_{match["match"]}_end')

        print("\n⏰ Расписание сканирования:")
        for match in MATCH_SCHEDULE:
            print(f"   📍 Матч {match['match']}: {match['scan1']} (старт) → {match['scan2']} (конец)")

        def run_schedule():
            while self.scanning_active:
                schedule.run_pending()
                time.sleep(1)

        thread = threading.Thread(target=run_schedule)
        thread.daemon = True
        thread.start()

    def stop_scheduled_scans(self):
        """Останавливает сканирование"""
        self.scanning_active = False
        schedule.clear()
        print("\n🛑 Сканирование остановлено")
        self.save_data()

    def set_clan_members(self, members: List[str]):
        """Устанавливает список членов клана"""
        self.clan_members = [m.strip() for m in members if m.strip()]
        print(f"\n✅ Члены клана ({len(self.clan_members)}):")
        for m in self.clan_members:
            print(f"   • {m}")
        self.save_data()

    def get_stats_summary(self) -> Dict:
        """Возвращает сводку по всем матчам"""
        summary = {}
        for match_key, players in self.scans.items():
            match_stats = []
            for player, data in players.items():
                if 'thrown' in data:
                    match_stats.append({
                        'player': player,
                        'thrown': data['thrown']
                    })
            match_stats.sort(key=lambda x: x['thrown'], reverse=True)
            summary[match_key] = match_stats
        return summary

    def get_player_total(self, player: str) -> int:
        """Возвращает общее количество гранат игрока за все матчи"""
        total = 0
        for match_key, players in self.scans.items():
            if player in players and 'thrown' in players[player]:
                total += players[player]['thrown']
        return total


# ==================== ИНИЦИАЛИЗАЦИЯ ====================
fetcher = CombinedStatsFetcher()


# ==================== МАРШРУТЫ ====================
@app.route('/')
def index():
    return '''
    <!DOCTYPE html>
    <html lang="ru">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Stalcraft - Статистика и клановая система</title>
        <script src="https://cdn.socket.io/4.5.0/socket.io.min.js"></script>
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            body {
                font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                min-height: 100vh;
                padding: 20px;
            }
            .container {
                max-width: 1400px;
                margin: 0 auto;
            }
            .header {
                background: white;
                border-radius: 15px;
                padding: 30px;
                margin-bottom: 30px;
                box-shadow: 0 10px 30px rgba(0,0,0,0.2);
                text-align: center;
                position: relative;
            }
            .menu-btn {
                position: absolute;
                top: 20px;
                left: 20px;
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                border-radius: 10px;
                padding: 10px 20px;
                cursor: pointer;
                font-size: 16px;
            }
            .menu-panel {
                position: fixed;
                top: 0;
                left: -400px;
                width: 350px;
                height: 100vh;
                background: white;
                box-shadow: 2px 0 20px rgba(0,0,0,0.3);
                transition: left 0.3s ease;
                z-index: 1000;
                padding: 80px 20px 20px;
                overflow-y: auto;
            }
            .menu-panel.open {
                left: 0;
            }
            .menu-item {
                background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
                border-radius: 10px;
                padding: 15px;
                margin-bottom: 15px;
                cursor: pointer;
                transition: transform 0.2s;
            }
            .menu-item:hover {
                transform: translateX(10px);
            }
            .overlay {
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                background: rgba(0,0,0,0.5);
                display: none;
                z-index: 999;
            }
            .overlay.active {
                display: block;
            }
            .time-display {
                background: #667eea;
                color: white;
                padding: 15px;
                border-radius: 10px;
                margin-bottom: 20px;
                text-align: center;
            }
            .tab-bar {
                display: flex;
                gap: 10px;
                margin-bottom: 20px;
                background: white;
                padding: 10px;
                border-radius: 10px;
            }
            .tab {
                flex: 1;
                padding: 10px;
                text-align: center;
                background: #f0f0f0;
                border-radius: 8px;
                cursor: pointer;
                transition: all 0.3s;
            }
            .tab.active {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
            }
            .match-card {
                background: linear-gradient(135deg, #f5f7fa 0%, #c3cfe2 100%);
                border-radius: 15px;
                padding: 20px;
                margin-bottom: 20px;
            }
            .match-header {
                display: flex;
                justify-content: space-between;
                align-items: center;
                margin-bottom: 15px;
            }
            .match-title {
                font-size: 1.3em;
                font-weight: bold;
                color: #333;
            }
            .match-time {
                background: #667eea;
                color: white;
                padding: 5px 15px;
                border-radius: 20px;
            }
            .player-row {
                display: flex;
                justify-content: space-between;
                align-items: center;
                background: white;
                padding: 10px;
                margin: 5px 0;
                border-radius: 8px;
            }
            .player-name {
                font-weight: bold;
                color: #333;
            }
            .grenade-count {
                background: #43e97b;
                color: white;
                padding: 3px 10px;
                border-radius: 15px;
            }
            .stats-grid {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
                gap: 15px;
                margin-top: 15px;
            }
            .stat-item {
                background: white;
                padding: 15px;
                border-radius: 8px;
            }
            .stat-label {
                color: #666;
                font-size: 14px;
                margin-bottom: 5px;
            }
            .stat-value {
                color: #333;
                font-size: 18px;
                font-weight: bold;
            }
            .category-title {
                font-size: 1.2em;
                font-weight: bold;
                color: #667eea;
                margin: 15px 0 10px;
                padding-bottom: 5px;
                border-bottom: 2px solid #667eea;
            }
            .clan-input {
                width: 100%;
                padding: 10px;
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                margin-bottom: 15px;
            }
            .btn {
                background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
                color: white;
                border: none;
                border-radius: 8px;
                padding: 10px 20px;
                cursor: pointer;
                width: 100%;
                margin: 5px 0;
            }
            .btn:hover {
                transform: translateY(-2px);
                box-shadow: 0 5px 20px rgba(102, 126, 234, 0.4);
            }
        </style>
    </head>
    <body>
        <div class="overlay" id="overlay" onclick="closeMenu()"></div>

        <div class="menu-panel" id="menuPanel">
            <h2 style="margin-bottom: 20px;">⚙️ Настройки</h2>

            <div class="time-display" id="timeDisplay">
                Загрузка времени...
            </div>

            <div class="tab-bar">
                <div class="tab active" onclick="switchTab('clan')">🎮 Клан</div>
                <div class="tab" onclick="switchTab('stats')">📊 Статистика</div>
            </div>

            <div id="clanTab">
                <h3>👥 Члены клана</h3>
                <textarea id="clanMembers" class="clan-input" rows="5" placeholder="Введите ники через запятую">Rubenis</textarea>
                <button class="btn" onclick="saveClanMembers()">💾 Сохранить</button>

                <h3 style="margin-top: 20px;">🎮 Управление сканированием</h3>
                <button class="btn" onclick="startScanning()">▶️ Запустить сканирование</button>
                <button class="btn" onclick="stopScanning()">⏹️ Остановить сканирование</button>
                <button class="btn" onclick="scanNow()">⚡ Сканировать сейчас</button>
                <button class="btn" onclick="showGrenadeStats()">💣 Статистика гранат клана</button>
            </div>

            <div id="statsTab" style="display: none;">
                <h3>👤 Статистика игроков</h3>
                <textarea id="statsPlayers" class="clan-input" rows="5" placeholder="Введите ники через запятую">Rubenis</textarea>
                <select id="regionSelect" class="clan-input">
                    <option value="">Автоопределение</option>
                    <option value="eu">EU</option>
                    <option value="ru">RU</option>
                    <option value="us">US</option>
                </select>
                <button class="btn" onclick="getPlayerStats()">📊 Получить статистику</button>
            </div>

            <p style="margin-top: 20px; color: #666; font-size: 12px;">
                Матч 1: 21:00 → 21:28<br>
                Матч 2: 21:30 → 21:58<br>
                Матч 3: 22:00 → 22:28
            </p>
        </div>

        <div class="container">
            <div class="header">
                <button class="menu-btn" onclick="toggleMenu()">☰ Меню</button>
                <h1>🎯 Stalcraft - Статистика и клановая система</h1>
                <p id="statusText">⏸️ Сканирование неактивно</p>
            </div>

            <div id="matchesContainer">
                <!-- Контент будет меняться в зависимости от вкладки -->
            </div>
        </div>

        <script>
            const socket = io();
            let currentTab = 'clan';
            let matchResults = {1: [], 2: [], 3: []};

            function updateTime() {
                const now = new Date();
                const msk = new Date(now.toLocaleString('en-US', { timeZone: 'Europe/Moscow' }));
                document.getElementById('timeDisplay').innerHTML = 
                    `🕐 Текущее время (МСК): ${msk.toLocaleTimeString()}`;
            }
            setInterval(updateTime, 1000);

            function toggleMenu() {
                document.getElementById('menuPanel').classList.toggle('open');
                document.getElementById('overlay').classList.toggle('active');
            }

            function closeMenu() {
                document.getElementById('menuPanel').classList.remove('open');
                document.getElementById('overlay').classList.remove('active');
            }

            function switchTab(tab) {
                currentTab = tab;
                document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
                event.target.classList.add('active');

                document.getElementById('clanTab').style.display = tab === 'clan' ? 'block' : 'none';
                document.getElementById('statsTab').style.display = tab === 'stats' ? 'block' : 'none';

                if (tab === 'clan') {
                    showGrenadeStats();
                }
            }

            // ========== КЛАНОВЫЕ ФУНКЦИИ ==========
            function saveClanMembers() {
                const members = document.getElementById('clanMembers').value;
                fetch('/api/clan/members', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ members: members })
                })
                .then(response => response.json())
                .then(data => {
                    alert(`✅ Сохранено ${data.count} игроков`);
                });
            }

            function startScanning() {
                fetch('/api/scan/start', { method: 'POST' })
                    .then(response => response.json())
                    .then(data => {
                        document.getElementById('statusText').innerHTML = '✅ Сканирование активно';
                    });
            }

            function stopScanning() {
                fetch('/api/scan/stop', { method: 'POST' })
                    .then(response => response.json())
                    .then(data => {
                        document.getElementById('statusText').innerHTML = '⏸️ Сканирование неактивно';
                    });
            }

            function scanNow() {
                fetch('/api/scan/now', { method: 'POST' })
                    .then(response => response.json())
                    .then(data => {
                        alert('✅ Сканирование запущено');
                    });
            }

            function showGrenadeStats() {
                fetch('/api/stats/grenades')
                    .then(response => response.json())
                    .then(data => {
                        displayGrenadeStats(data);
                        closeMenu();
                    });
            }

            function displayGrenadeStats(data) {
                const container = document.getElementById('matchesContainer');
                let html = '<h2>💣 Статистика гранат клана</h2>';

                for (const [match, players] of Object.entries(data)) {
                    html += `<div class="match-card">`;
                    html += `<div class="match-header">`;
                    html += `<span class="match-title">Матч ${match.replace('match_', '')}</span>`;
                    html += `</div>`;

                    players.forEach(player => {
                        html += `
                            <div class="player-row">
                                <span class="player-name">${player.player}</span>
                                <span class="grenade-count">${player.thrown} гранат</span>
                            </div>
                        `;
                    });

                    html += `</div>`;
                }

                container.innerHTML = html;
            }

            // ========== ФУНКЦИИ СТАТИСТИКИ ==========
            function getPlayerStats() {
                const players = document.getElementById('statsPlayers').value;
                const region = document.getElementById('regionSelect').value;

                fetch('/api/player/stats', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ players: players, region: region })
                })
                .then(response => response.json())
                .then(data => {
                    displayPlayerStats(data);
                    closeMenu();
                });
            }

            function displayPlayerStats(players) {
                const container = document.getElementById('matchesContainer');
                let html = '<h2>📊 Статистика игроков</h2>';

                players.forEach(player => {
                    html += `<div class="match-card">`;
                    html += `<div class="match-header">`;
                    html += `<span class="match-title">${player.player}</span>`;
                    html += `<span class="match-time">${player.region.toUpperCase()}</span>`;
                    html += `</div>`;

                    const categories = ['Survival', 'Combat', 'Exploration', 'Economy', 'Session Modes'];
                    categories.forEach(cat => {
                        if (player.categories[cat] && Object.keys(player.categories[cat]).length > 0) {
                            html += `<div class="category-title">${cat}</div>`;
                            html += `<div class="stats-grid">`;

                            for (const [name, value] of Object.entries(player.categories[cat])) {
                                html += `
                                    <div class="stat-item">
                                        <div class="stat-label">${name}</div>
                                        <div class="stat-value">${value}</div>
                                    </div>
                                `;
                            }

                            html += `</div>`;
                        }
                    });

                    html += `</div>`;
                });

                container.innerHTML = html;
            }

            // WebSocket обработчики
            socket.on('scan_update', (data) => {
                console.log('Скан:', data);
            });

            socket.on('match_results', (data) => {
                console.log('Результаты матча:', data);
                matchResults[data.match] = data.stats;
                if (currentTab === 'clan') {
                    displayGrenadeStats({[`match_${data.match}`]: data.stats});
                }
            });

            // Инициализация
            updateTime();
            showGrenadeStats();
        </script>
    </body>
    </html>
    '''


# ==================== API МАРШРУТЫ ====================

# Клановые маршруты
@app.route('/api/clan/members', methods=['POST'])
def set_clan_members():
    data = request.json
    members_text = data.get('members', '')
    members = [m.strip() for m in members_text.split(',') if m.strip()]
    fetcher.set_clan_members(members)
    return jsonify({"count": len(members), "members": members})


@app.route('/api/scan/start', methods=['POST'])
def start_scanning():
    if fetcher.clan_members:
        fetcher.start_scheduled_scans()
        return jsonify({"status": "started"})
    return jsonify({"error": "Нет членов клана"}), 400


@app.route('/api/scan/stop', methods=['POST'])
def stop_scanning():
    fetcher.stop_scheduled_scans()
    return jsonify({"status": "stopped"})


@app.route('/api/scan/now', methods=['POST'])
def scan_now():
    if not fetcher.clan_members:
        return jsonify({"error": "Нет членов клана"}), 400

    now = datetime.now()
    current_time = now.strftime("%H:%M")

    for match in MATCH_SCHEDULE:
        if current_time == match['scan1']:
            fetcher.scan_match(match['match'], 'start')
            return jsonify({"status": "scanning", "match": match['match'], "type": "start"})
        elif current_time == match['scan2']:
            fetcher.scan_match(match['match'], 'end')
            return jsonify({"status": "scanning", "match": match['match'], "type": "end"})

    return jsonify({"error": "Нет запланированного скана в это время"}), 400


@app.route('/api/stats/grenades')
def get_grenade_stats():
    return jsonify(fetcher.get_stats_summary())


# Маршруты для статистики игроков
@app.route('/api/player/stats', methods=['POST'])
def get_player_stats():
    data = request.json
    players_input = data.get('players', '')
    region = data.get('region', '') or None

    players = [p.strip() for p in players_input.split(',') if p.strip()]

    if not players:
        return jsonify({"error": "Нет игроков"}), 400

    results = fetcher.get_multiple_players_stats(players, region)
    return jsonify(results)


@app.route('/api/player/<name>')
def get_player(name):
    region = request.args.get('region')
    stats = fetcher.get_player_full_stats(name, region)
    if stats:
        return jsonify(stats)
    return jsonify({"error": "Игрок не найден"}), 404


# ==================== ЗАПУСК ====================
if __name__ == '__main__':
    print("=" * 80)
    print("🎯 STALCRAFT - СТАТИСТИКА И КЛАНОВАЯ СИСТЕМА")
    print("=" * 80)
    print("📍 Адрес: http://localhost:5000")
    print("💾 Данные клана сохраняются в файл: " + DATA_FILE)
    print("\n📅 Расписание матчей (МСК):")
    for match in MATCH_SCHEDULE:
        print(f"   📍 Матч {match['match']}: {match['scan1']} → {match['scan2']}")
    print("\n📊 Доступные функции:")
    print("   • Клановая система с автосканированием")
    print("   • Полная статистика игроков")
    print("=" * 80)

    socketio.run(app, debug=True, port=5000, allow_unsafe_werkzeug=True)