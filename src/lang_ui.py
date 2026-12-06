import os, re, json
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

CFG_LANG = "/var/tmp/auto-cpufreq-lang.txt"
LANGUAGES = [('Русский', '🇷🇺 Русский'), ('Українська', '🇺🇦 Українська'), ('English', '🇬🇧 English'), ('Polski', '🇵🇱 Polski'), ('Deutsch', '🇩🇪 Deutsch'), ('Français', '🇫🇷 Français'), ('Español', '🇪🇸 Español'), ('Português', '🇵🇹 Português'), ('Italiano', '🇮🇹 Italiano'), ('中文', '🇨🇳 中文'), ('日本語', '🇯🇵 日本語')]

TRANSLATIONS = {
  "System Information": {
    "Русский": "Информация о системе",
    "Українська": "Інформація про систему",
    "Polski": "Informacje o systemie",
    "Deutsch": "Systeminformationen",
    "Français": "Informations système",
    "Español": "Información del sistema",
    "Português": "Informações do sistema",
    "Italiano": "Informazioni di sistema",
    "中文": "系统信息",
    "日本語": "システム情報"
  },
  "CPU Statistics": {
    "Русский": "Статистика процессора",
    "Українська": "Статистика процесора",
    "Polski": "Statystyki procesora",
    "Deutsch": "CPU-Statistiken",
    "Français": "Statistiques CPU",
    "Español": "Estadísticas de CPU",
    "Português": "Estatísticas da CPU",
    "Italiano": "Statistiche CPU",
    "中文": "处理器统计",
    "日本語": "CPU統計"
  },
  "System Statistics": {
    "Русский": "Статистика системы",
    "Українська": "Статистика системи",
    "Polski": "Statystyki systemu",
    "Deutsch": "Systemstatistiken",
    "Français": "Statistiques système",
    "Español": "Estadísticas del sistema",
    "Português": "Estatísticas do sistema",
    "Italiano": "Statistiche di sistema",
    "中文": "系统统计",
    "日本語": "システム統計"
  },
  "Controls": {
    "Русский": "Управление",
    "Українська": "Керування",
    "Polski": "Sterowanie",
    "Deutsch": "Steuerung",
    "Français": "Contrôles",
    "Español": "Controles",
    "Português": "Controles",
    "Italiano": "Controlli",
    "中文": "控制",
    "日本語": "コントロール"
  },
  "Main CPU Frequency": {
    "Русский": "Управление частотой процессора",
    "Українська": "Керування частотою процесора",
    "Polski": "Zarządzanie częstotliwością CPU",
    "Deutsch": "CPU-Frequenzsteuerung",
    "Français": "Contrôle de la fréquence CPU",
    "Español": "Control de frecuencia de CPU",
    "Português": "Controle de frequência da CPU",
    "Italiano": "Controllo frequenza CPU",
    "中文": "处理器频率控制",
    "日本語": "CPU周波数制御"
  },
  "Platform Profile": {
    "Русский": "Профиль платформы",
    "Українська": "Профіль платформи",
    "Polski": "Profil platformy",
    "Deutsch": "Plattformprofil",
    "Français": "Profil de plateforme",
    "Español": "Perfil de plataforma",
    "Português": "Perfil da plataforma",
    "Italiano": "Profilo piattaforma",
    "中文": "平台配置文件",
    "日本語": "プラットフォームプロファイル"
  },
  "CPU Power State": {
    "Русский": "Состояние питания ЦП",
    "Українська": "Стан живлення ЦП",
    "Polski": "Stan zasilania CPU",
    "Deutsch": "CPU-Energiestatus",
    "Français": "État d'alimentation CPU",
    "Español": "Estado de energía CPU",
    "Português": "Estado de energia da CPU",
    "Italiano": "Stato alimentazione CPU",
    "中文": "CPU电源状态",
    "日本語": "CPU電源状態"
  },
  "Battery": {
    "Русский": "Батарея",
    "Українська": "Батарея",
    "Polski": "Bateria",
    "Deutsch": "Akku",
    "Français": "Batterie",
    "Español": "Batería",
    "Português": "Bateria",
    "Italiano": "Batteria",
    "中文": "电池",
    "日本語": "バッテリー"
  },
  "Linux distro": {
    "Русский": "Дистрибутив Linux",
    "Українська": "Дистрибутив Linux",
    "Polski": "Dystrybucja Linux",
    "Deutsch": "Linux-Distribution",
    "Français": "Distribution Linux",
    "Español": "Distribución Linux",
    "Português": "Distribuição Linux",
    "Italiano": "Distribuzione Linux",
    "中文": "Linux 发行版",
    "日本語": "Linuxディストリビューション"
  },
  "Linux kernel": {
    "Русский": "Ядро Linux",
    "Українська": "Ядро Linux",
    "Polski": "Jądro Linux",
    "Deutsch": "Linux-Kernel",
    "Français": "Noyau Linux",
    "Español": "Kernel Linux",
    "Português": "Kernel Linux",
    "Italiano": "Kernel Linux",
    "中文": "Linux 内核",
    "日本語": "Linuxカーネル"
  },
  "Processor": {
    "Русский": "Процессор",
    "Українська": "Процесор",
    "Polski": "Procesor",
    "Deutsch": "Prozessor",
    "Français": "Processeur",
    "Español": "Procesador",
    "Português": "Processador",
    "Italiano": "Processore",
    "中文": "处理器",
    "日本語": "プロセッサ"
  },
  "Logical CPUs": {
    "Русский": "Логических ядер",
    "Українська": "Логічних ядер",
    "Polski": "Rdzenie logiczne",
    "Deutsch": "Logische CPUs",
    "Français": "Cœurs logiques",
    "Español": "Núcleos lógicos",
    "Português": "Núcleos lógicos",
    "Italiano": "CPU logiche",
    "中文": "逻辑核心数",
    "日本語": "論理CPU数"
  },
  "Architecture": {
    "Русский": "Архитектура",
    "Українська": "Архітектура",
    "Polski": "Architektura",
    "Deutsch": "Architektur",
    "Français": "Architecture",
    "Español": "Arquitectura",
    "Português": "Arquitetura",
    "Italiano": "Architettura",
    "中文": "架构",
    "日本語": "アーキテクチャ"
  },
  "CPU driver": {
    "Русский": "Драйвер ЦП",
    "Українська": "Драйвер ЦП",
    "Polski": "Sterownik CPU",
    "Deutsch": "CPU-Treiber",
    "Français": "Pilote CPU",
    "Español": "Controlador CPU",
    "Português": "Driver da CPU",
    "Italiano": "Driver CPU",
    "中文": "CPU 驱动",
    "日本語": "CPUドライバ"
  },
  "Maximum frequency": {
    "Русский": "Максимальная частота",
    "Українська": "Максимальна частота",
    "Polski": "Maksymalna częstotliwość",
    "Deutsch": "Maximale Frequenz",
    "Français": "Fréquence maximale",
    "Español": "Frecuencia máxima",
    "Português": "Frequência máxima",
    "Italiano": "Frequenza massima",
    "中文": "最高频率",
    "日本語": "最大周波数"
  },
  "Minimum frequency": {
    "Русский": "Минимальная частота",
    "Українська": "Мінімальна частота",
    "Polski": "Minimalna częstotliwość",
    "Deutsch": "Minimale Frequenz",
    "Français": "Fréquence minimale",
    "Español": "Frecuencia mínima",
    "Português": "Frequência mínima",
    "Italiano": "Frequenza minima",
    "中文": "最低频率",
    "日本語": "最小周波数"
  },
  "Usage": {
    "Русский": "Загрузка",
    "Українська": "Завантаження",
    "Polski": "Użycie",
    "Deutsch": "Auslastung",
    "Français": "Utilisation",
    "Español": "Uso",
    "Português": "Uso",
    "Italiano": "Utilizzo",
    "中文": "使用率",
    "日本語": "使用率"
  },
  "Temperature": {
    "Русский": "Температура",
    "Українська": "Температура",
    "Polski": "Temperatura",
    "Deutsch": "Temperatur",
    "Français": "Température",
    "Español": "Temperatura",
    "Português": "Temperatura",
    "Italiano": "Temperatura",
    "中文": "温度",
    "日本語": "温度"
  },
  "Frequency": {
    "Русский": "Частота",
    "Українська": "Частота",
    "Polski": "Częstotliwość",
    "Deutsch": "Frequenz",
    "Français": "Fréquence",
    "Español": "Frecuencia",
    "Português": "Frequência",
    "Italiano": "Frequenza",
    "中文": "频率",
    "日本語": "周波数"
  },
  "CPU usage": {
    "Русский": "Загрузка ЦП",
    "Українська": "Завантаження ЦП",
    "Polski": "Użycie CPU",
    "Deutsch": "CPU-Auslastung",
    "Français": "Utilisation CPU",
    "Español": "Uso de CPU",
    "Português": "Uso da CPU",
    "Italiano": "Utilizzo CPU",
    "中文": "CPU 使用率",
    "日本語": "CPU使用率"
  },
  "System load": {
    "Русский": "Нагрузка на систему",
    "Українська": "Навантаження на систему",
    "Polski": "Obciążenie systemu",
    "Deutsch": "Systemlast",
    "Français": "Charge système",
    "Español": "Carga del sistema",
    "Português": "Carga do sistema",
    "Italiano": "Carico di sistema",
    "中文": "系统负载",
    "日本語": "システム負荷"
  },
  "Load average (1 / 5 / 15 min)": {
    "Русский": "Средняя нагрузка (1 / 5 / 15 мин)",
    "Українська": "Середнє навантаження (1 / 5 / 15 хв)",
    "Polski": "Średnie obciążenie (1 / 5 / 15 min)",
    "Deutsch": "Durchschnittslast (1 / 5 / 15 Min.)",
    "Français": "Charge moyenne (1 / 5 / 15 min)",
    "Español": "Carga media (1 / 5 / 15 min)",
    "Português": "Carga média (1 / 5 / 15 min)",
    "Italiano": "Carico medio (1 / 5 / 15 min)",
    "中文": "平均负载 (1 / 5 / 15 分钟)",
    "日本語": "平均負荷 (1 / 5 / 15 分)"
  },
  "Average CPU temperature": {
    "Русский": "Средняя температура ЦП",
    "Українська": "Середня температура ЦП",
    "Polski": "Średnia temperatura CPU",
    "Deutsch": "Durchschn. CPU-Temperatur",
    "Français": "Température CPU moyenne",
    "Español": "Temperatura media CPU",
    "Português": "Temperatura média da CPU",
    "Italiano": "Temperatura media CPU",
    "中文": "CPU 平均温度",
    "日本語": "CPU平均温度"
  },
  "Governor": {
    "Русский": "Профиль",
    "Українська": "Профіль",
    "Polski": "Zarządca",
    "Deutsch": "Regler",
    "Français": "Gouverneur",
    "Español": "Gobernador",
    "Português": "Governador",
    "Italiano": "Governor",
    "中文": "调速器",
    "日本語": "ガバナー"
  },
  "CPU Turbo Override": {
    "Русский": "Управление Turbo Boost",
    "Українська": "Керування Turbo Boost",
    "Polski": "Sterowanie Turbo Boost",
    "Deutsch": "Turbo-Boost-Steuerung",
    "Français": "Contrôle Turbo Boost",
    "Español": "Control Turbo Boost",
    "Português": "Controle Turbo Boost",
    "Italiano": "Controllo Turbo Boost",
    "中文": "睿频控制",
    "日本語": "ターボブースト制御"
  },
  "Default": {
    "Русский": "По умолчанию",
    "Українська": "За замовчуванням",
    "Polski": "Domyślny",
    "Deutsch": "Standard",
    "Français": "Par défaut",
    "Español": "Por defecto",
    "Português": "Padrão",
    "Italiano": "Predefinito",
    "中文": "默认",
    "日本語": "デフォルト"
  },
  "Powersave": {
    "Русский": "Энергосбережение",
    "Українська": "Енергозбереження",
    "Polski": "Oszczędzanie energii",
    "Deutsch": "Energiesparen",
    "Français": "Économie d'énergie",
    "Español": "Ahorro de energía",
    "Português": "Economia de energia",
    "Italiano": "Risparmio energetico",
    "中文": "省电模式",
    "日本語": "省電力"
  },
  "Performance": {
    "Русский": "Производительность",
    "Українська": "Продуктивність",
    "Polski": "Wydajność",
    "Deutsch": "Leistung",
    "Français": "Performance",
    "Español": "Rendimiento",
    "Português": "Desempenho",
    "Italiano": "Prestazioni",
    "中文": "高性能",
    "日本語": "パフォーマンス"
  },
  "Auto": {
    "Русский": "Авто",
    "Українська": "Авто",
    "Polski": "Auto",
    "Deutsch": "Auto",
    "Français": "Auto",
    "Español": "Auto",
    "Português": "Auto",
    "Italiano": "Auto",
    "中文": "自动",
    "日本語": "自動"
  },
  "Never": {
    "Русский": "Никогда",
    "Українська": "Ніколи",
    "Polski": "Nigdy",
    "Deutsch": "Nie",
    "Français": "Jamais",
    "Español": "Nunca",
    "Português": "Nunca",
    "Italiano": "Mai",
    "中文": "从不",
    "日本語": "無効"
  },
  "Always": {
    "Русский": "Всегда",
    "Українська": "Завжди",
    "Polski": "Zawsze",
    "Deutsch": "Immer",
    "Français": "Toujours",
    "Español": "Siempre",
    "Português": "Sempre",
    "Italiano": "Sempre",
    "中文": "始终",
    "日本語": "常に有効"
  },
  "Default (Auto)": {
    "Русский": "По дефолту",
    "Українська": "За дефолтом",
    "Polski": "Domyślny",
    "Deutsch": "Standard",
    "Français": "Par défaut",
    "Español": "Por defecto",
    "Português": "Padrão",
    "Italiano": "Predefinito",
    "中文": "默认",
    "日本語": "デフォルト"
  },
  "Autostart on system login": {
    "Русский": "Автозапуск при входе в систему",
    "Українська": "Автозапуск під час входу в систему",
    "Polski": "Autostart przy logowaniu",
    "Deutsch": "Autostart bei Anmeldung",
    "Français": "Démarrage automatique",
    "Español": "Inicio automático al entrar",
    "Português": "Iniciar com o sistema",
    "Italiano": "Avvio automatico all'accesso",
    "中文": "开机自启动",
    "日本語": "ログイン時に自動起動"
  },
  "Configuration file:": {
    "Русский": "Файл конфигурации:",
    "Українська": "Файл конфігурації:",
    "Polski": "Plik konfiguracyjny:",
    "Deutsch": "Konfigurationsdatei:",
    "Français": "Fichier de configuration :",
    "Español": "Archivo de configuración:",
    "Português": "Arquivo de configuração:",
    "Italiano": "File di configurazione:",
    "中文": "配置文件：",
    "日本語": "設定ファイル:"
  },
  "Interface": {
    "Русский": "Интерфейс",
    "Українська": "Інтерфейс",
    "Polski": "Interfejs",
    "Deutsch": "Schnittstelle",
    "Français": "Interface",
    "Español": "Interfaz",
    "Português": "Interface",
    "Italiano": "Interfaccia",
    "中文": "接口",
    "日本語": "インターフェース"
  },
  "Not detected": {
    "Русский": "Не обнаружен",
    "Українська": "Не виявлено",
    "Polski": "Nie wykryto",
    "Deutsch": "Nicht erkannt",
    "Français": "Non détecté",
    "Español": "No detectado",
    "Português": "Não detectado",
    "Italiano": "Non rilevato",
    "中文": "未检测到",
    "日本語": "未検出"
  },
  "Unavailable": {
    "Русский": "Недоступно",
    "Українська": "Недоступно",
    "Polski": "Niedostępne",
    "Deutsch": "Nicht verfügbar",
    "Français": "Indisponible",
    "Español": "No disponible",
    "Português": "Indisponível",
    "Italiano": "Non disponibile",
    "中文": "不可用",
    "日本語": "利用不可"
  },
  "Turbo Boost": {
    "Русский": "Турбо-буст",
    "Українська": "Турбо-буст",
    "Polski": "Turbo Boost",
    "Deutsch": "Turbo Boost",
    "Français": "Turbo Boost",
    "Español": "Turbo Boost",
    "Português": "Turbo Boost",
    "Italiano": "Turbo Boost",
    "中文": "睿频加速",
    "日本語": "ターボブースト"
  },
  "Status": {
    "Русский": "Статус",
    "Українська": "Статус",
    "Polski": "Status",
    "Deutsch": "Status",
    "Français": "Statut",
    "Español": "Estado",
    "Português": "Status",
    "Italiano": "Stato",
    "中文": "状态",
    "日本語": "ステータス"
  },
  "Not charging": {
    "Русский": "Не заряжается",
    "Українська": "Не заряджається",
    "Polski": "Nie ładuje",
    "Deutsch": "Lädt nicht",
    "Français": "Ne charge pas",
    "Español": "No está cargando",
    "Português": "Não está carregando",
    "Italiano": "Non in carica",
    "中文": "未充电",
    "日本語": "充電していません"
  },
  "Charging": {
    "Русский": "Заряжается",
    "Українська": "Заряджається",
    "Polski": "Ładowanie",
    "Deutsch": "Wird geladen",
    "Français": "En charge",
    "Español": "Cargando",
    "Português": "Carregando",
    "Italiano": "In carica",
    "中文": "充电中",
    "日本語": "充電中"
  },
  "Discharging": {
    "Русский": "Разряжается",
    "Українська": "Розряджається",
    "Polski": "Rozładowywanie",
    "Deutsch": "Entlädt",
    "Français": "Décharge",
    "Español": "Descargando",
    "Português": "Descarregando",
    "Italiano": "In scarica",
    "中文": "放电中",
    "日本語": "放電中"
  },
  "Full": {
    "Русский": "Заряжена",
    "Українська": "Заряджена",
    "Polski": "Naładowana",
    "Deutsch": "Voll",
    "Français": "Pleine",
    "Español": "Completa",
    "Português": "Cheia",
    "Italiano": "Carica",
    "中文": "已充满",
    "日本語": "満充電"
  },
  "Charge": {
    "Русский": "Заряд",
    "Українська": "Заряд",
    "Polski": "Poziom naładowania",
    "Deutsch": "Ladestand",
    "Français": "Charge",
    "Español": "Carga",
    "Português": "Carga",
    "Italiano": "Carica",
    "中文": "电量",
    "日本語": "充電残量"
  },
  "AC power": {
    "Русский": "Питание от сети",
    "Українська": "Живлення від мережі",
    "Polski": "Zasilanie sieciowe",
    "Deutsch": "Netzstrom",
    "Français": "Alimentation secteur",
    "Español": "Alimentación CA",
    "Português": "Energia AC",
    "Italiano": "Alimentazione CA",
    "中文": "交流电源",
    "日本語": "AC電源"
  },
  "Connected": {
    "Русский": "Подключено",
    "Українська": "Підключено",
    "Polski": "Podłączono",
    "Deutsch": "Verbunden",
    "Français": "Connecté",
    "Español": "Conectado",
    "Português": "Conectado",
    "Italiano": "Connesso",
    "中文": "已连接",
    "日本語": "接続済み"
  },
  "Disconnected": {
    "Русский": "Отключено",
    "Українська": "Відключено",
    "Polski": "Odłączono",
    "Deutsch": "Getrennt",
    "Français": "Déconnecté",
    "Español": "Desconectado",
    "Português": "Desconectado",
    "Italiano": "Disconnesso",
    "中文": "已断开",
    "日本語": "未接続"
  },
  "Start threshold": {
    "Русский": "Порог начала зарядки",
    "Українська": "Поріг початку заряджання",
    "Polski": "Próg rozpoczęcia ładowania",
    "Deutsch": "Ladebeginn-Schwelle",
    "Français": "Seuil de début de charge",
    "Español": "Umbral de inicio de carga",
    "Português": "Limite inicial de carga",
    "Italiano": "Soglia inizio carica",
    "中文": "开始充电阈值",
    "日本語": "充電開始しきい値"
  },
  "Stop threshold": {
    "Русский": "Порог остановки зарядки",
    "Українська": "Поріг зупинки заряджання",
    "Polski": "Próg zatrzymania ładowania",
    "Deutsch": "Ladestopp-Schwelle",
    "Français": "Seuil d'arrêt de charge",
    "Español": "Umbral de fin de carga",
    "Português": "Limite final de carga",
    "Italiano": "Soglia fine carica",
    "中文": "停止充电阈值",
    "日本語": "充電停止しきい値"
  },
  "Battery power": {
    "Русский": "Мощность батареи",
    "Українська": "Потужність батареї",
    "Polski": "Moc baterii",
    "Deutsch": "Akkuleistung",
    "Français": "Puissance batterie",
    "Español": "Potencia de batería",
    "Português": "Potência da bateria",
    "Italiano": "Potenza batteria",
    "中文": "电池功率",
    "日本語": "バッテリー電力"
  },
  "Advanced Settings": {
    "Русский": "Дополнительные настройки",
    "Українська": "Додаткові налаштування",
    "Polski": "Ustawienia zaawansowane",
    "Deutsch": "Erweiterte Einstellungen",
    "Français": "Paramètres avancés",
    "Español": "Configuración avanzada",
    "Português": "Configurações avançadas",
    "Italiano": "Impostazioni avanzate",
    "中文": "高级设置",
    "日本語": "詳細設定"
  },
  "Hide Advanced Settings": {
    "Русский": "Скрыть доп. настройки",
    "Українська": "Сховати дод. налаштування",
    "Polski": "Ukryj zaawansowane",
    "Deutsch": "Erweiterte ausblenden",
    "Français": "Masquer les options avancées",
    "Español": "Ocultar configuración avanzada",
    "Português": "Ocultar configurações",
    "Italiano": "Nascondi impostazioni avanzate",
    "中文": "隐藏高级设置",
    "日本語": "詳細設定を隠す"
  },
  "Bluetooth on Boot": {
    "Русский": "Bluetooth при запуске",
    "Українська": "Bluetooth під час запуску",
    "Polski": "Bluetooth przy starcie",
    "Deutsch": "Bluetooth beim Start",
    "Français": "Bluetooth au démarrage",
    "Español": "Bluetooth al iniciar",
    "Português": "Bluetooth ao iniciar",
    "Italiano": "Bluetooth all'avvio",
    "中文": "开机蓝牙",
    "日本語": "起動時のBluetooth"
  },
  "On": {
    "Русский": "Вкл",
    "Українська": "Увімк",
    "Polski": "Wł.",
    "Deutsch": "Ein",
    "Français": "Activé",
    "Español": "Activado",
    "Português": "Ligado",
    "Italiano": "On",
    "中文": "开启",
    "日本語": "オン"
  },
  "Off": {
    "Русский": "Выкл",
    "Українська": "Вимк",
    "Polski": "Wył.",
    "Deutsch": "Aus",
    "Français": "Désactivé",
    "Español": "Desactivado",
    "Português": "Desligado",
    "Italiano": "Off",
    "中文": "关闭",
    "日本語": "オフ"
  },
  "Refresh interval": {
    "Русский": "Интервал обновления",
    "Українська": "Інтервал оновлення",
    "Polski": "Interwał odświeżania",
    "Deutsch": "Aktualisierungsintervall",
    "Français": "Intervalle d'actualisation",
    "Español": "Intervalo de actualización",
    "Português": "Intervalo de atualização",
    "Italiano": "Intervallo aggiornamento",
    "中文": "刷新间隔",
    "日本語": "更新間隔"
  },
  "Remove Daemon": {
    "Русский": "Удалить службу",
    "Українська": "Видалити службу",
    "Polski": "Usuń usługę",
    "Deutsch": "Dienst entfernen",
    "Français": "Supprimer le démon",
    "Español": "Eliminar servicio",
    "Português": "Remover serviço",
    "Italiano": "Rimuovi demone",
    "中文": "移除后台服务",
    "日本語": "デーモンを削除"
  },
  "Install Daemon": {
    "Русский": "Установить службу",
    "Українська": "Встановити службу",
    "Polski": "Zainstaluj usługę",
    "Deutsch": "Dienst installieren",
    "Français": "Installer le démon",
    "Español": "Instalar servicio",
    "Português": "Instalar serviço",
    "Italiano": "Installa demone",
    "中文": "安装后台服务",
    "日本語": "デーモンをインストール"
  },
  "Enable debug logging": {
    "Русский": "Включить логи отладки",
    "Українська": "Увімкнути логи налагодження",
    "Polski": "Włącz logi debugowania",
    "Deutsch": "Debug-Protokoll aktivieren",
    "Français": "Activer les journaux de débogage",
    "Español": "Activar registro de depuración",
    "Português": "Ativar log de depuração",
    "Italiano": "Attiva log di debug",
    "中文": "启用调试日志",
    "日本語": "デバッグログを有効化"
  },
  "Disable debug logging": {
    "Русский": "Отключить логи отладки",
    "Українська": "Вимкнути логи налагодження",
    "Polski": "Wyłącz logi debugowania",
    "Deutsch": "Debug-Protokoll deaktivieren",
    "Français": "Désactiver les journaux",
    "Español": "Desactivar registro",
    "Português": "Desativar log",
    "Italiano": "Disattiva log di debug",
    "中文": "禁用调试日志",
    "日本語": "デバッグログを無効化"
  },
  "Debug log location": {
    "Русский": "Папка отладочных логов",
    "Українська": "Папка логів налагодження",
    "Polski": "Lokalizacja logów",
    "Deutsch": "Speicherort der Logs",
    "Français": "Emplacement des journaux",
    "Español": "Ubicación de registros",
    "Português": "Local dos logs",
    "Italiano": "Posizione log di debug",
    "中文": "调试日志路径",
    "日本語": "デバッグログの場所"
  },
  "About": {
    "Русский": "О программе",
    "Українська": "Про програму",
    "Polski": "O programie",
    "Deutsch": "Über",
    "Français": "À propos",
    "Español": "Acerca de",
    "Português": "Sobre",
    "Italiano": "Informazioni",
    "中文": "关于",
    "日本語": "このアプリについて"
  },
  "Interface Skin": {
    "Русский": "Скин интерфейса",
    "Українська": "Скін інтерфейсу",
    "Polski": "Skórka interfejsu",
    "Deutsch": "Oberflächen-Design",
    "Français": "Thème de l'interface",
    "Español": "Tema de interfaz",
    "Português": "Tema da interface",
    "Italiano": "Tema interfaccia",
    "中文": "界面皮肤",
    "日本語": "インターフェーススキン"
  },
  "Neon": {
    "Русский": "Неон",
    "Українська": "Неон",
    "Polski": "Neon",
    "Deutsch": "Neon",
    "Français": "Néon",
    "Español": "Neón",
    "Português": "Neon",
    "Italiano": "Neon",
    "中文": "霓虹",
    "日本語": "ネオン"
  },
  "Intel": {
    "Русский": "Интел",
    "Українська": "Інтел",
    "Polski": "Intel",
    "Deutsch": "Intel",
    "Français": "Intel",
    "Español": "Intel",
    "Português": "Intel",
    "Italiano": "Intel",
    "中文": "英特尔蓝",
    "日本語": "インテル"
  },
  "Standard": {
    "Русский": "Стандарт",
    "Українська": "Стандарт",
    "Polski": "Standard",
    "Deutsch": "Standard",
    "Français": "Standard",
    "Español": "Estándar",
    "Português": "Padrão",
    "Italiano": "Standard",
    "中文": "标准",
    "日本語": "標準"
  },
  "Language": {
    "Русский": "Язык",
    "Українська": "Мова",
    "Polski": "Język",
    "Deutsch": "Sprache",
    "Français": "Langue",
    "Español": "Idioma",
    "Português": "Idioma",
    "Italiano": "Lingua",
    "中文": "语言",
    "日本語": "言語"
  },
  "CPU Voltage": {
    "Русский": "Напряжение ЦП",
    "Українська": "Напруга ЦП",
    "Polski": "Napięcie CPU",
    "Deutsch": "CPU-Spannung",
    "Français": "Tension CPU",
    "Español": "Voltaje CPU",
    "Português": "Tensão da CPU",
    "Italiano": "Tensione CPU",
    "中文": "CPU 电压",
    "日本語": "CPU電圧"
  },
  "CPU Power": {
    "Русский": "Потребление ЦП",
    "Українська": "Споживання ЦП",
    "Polski": "Pobór mocy CPU",
    "Deutsch": "CPU-Leistung",
    "Français": "Consommation CPU",
    "Español": "Consumo CPU",
    "Português": "Consumo da CPU",
    "Italiano": "Consumo CPU",
    "中文": "CPU 功耗",
    "日本語": "CPU消費電力"
  },
  "Updates": {
    "Русский": "Обновления",
    "Українська": "Оновлення",
    "Polski": "Aktualizacje",
    "Deutsch": "Updates",
    "Français": "Mises à jour",
    "Español": "Actualizaciones",
    "Português": "Atualizações",
    "Italiano": "Aggiornamenti",
    "中文": "检查更新",
    "日本語": "アップデート"
  },
  "Save": {
    "Русский": "Сохранить",
    "Українська": "Зберегти",
    "Polski": "Zapisz",
    "Deutsch": "Speichern",
    "Français": "Enregistrer",
    "Español": "Guardar",
    "Português": "Salvar",
    "Italiano": "Salva",
    "中文": "保存",
    "日本語": "保存"
  },
  "Silent update check on startup": {
    "Русский": "Тихая проверка обновлений при запуске",
    "Українська": "Тиха перевірка оновлень під час запуску",
    "Polski": "Ciche sprawdzanie aktualizacji przy starcie",
    "Deutsch": "Stille Update-Prüfung beim Start",
    "Français": "Vérification silencieuse au démarrage",
    "Español": "Comprobación silenciosa al iniciar",
    "Português": "Verificação silenciosa ao iniciar",
    "Italiano": "Controllo silenzioso all'avvio",
    "中文": "启动时静默检查更新",
    "日本語": "起動時に自動更新確認"
  },
  "Check Mod Updates": {
    "Русский": "Проверить обновления мода",
    "Українська": "Перевірити оновлення мода",
    "Polski": "Sprawdź aktualizacje moda",
    "Deutsch": "Mod-Updates prüfen",
    "Français": "Vérifier les mises à jour du mod",
    "Español": "Buscar actualizaciones del mod",
    "Português": "Verificar atualizações do mod",
    "Italiano": "Controlla aggiornamenti mod",
    "中文": "检查修改版更新",
    "日本語": "MODの更新を確認"
  },
  "Install .deb Update": {
    "Русский": "Установить .deb обновление",
    "Українська": "Встановити .deb оновлення",
    "Polski": "Zainstaluj aktualizację .deb",
    "Deutsch": ".deb-Update installieren",
    "Français": "Installer la mise à jour .deb",
    "Español": "Instalar actualización .deb",
    "Português": "Instalar atualização .deb",
    "Italiano": "Installa aggiornamento .deb",
    "中文": "安装 .deb 更新",
    "日本語": ".deb 更新をインストール"
  },
  "Check Upstream Core": {
    "Русский": "Проверить ядро оригинала",
    "Українська": "Перевірити ядро оригіналу",
    "Polski": "Sprawdź rdzeń oryginału",
    "Deutsch": "Original-Kern prüfen",
    "Français": "Vérifier le noyau original",
    "Español": "Comprobar núcleo original",
    "Português": "Verificar núcleo original",
    "Italiano": "Controlla core originale",
    "中文": "检查原版核心",
    "日本語": "オリジナルコアを確認"
  },
  "Backup / Restore Mod": {
    "Русский": "Создать резервную копию мода",
    "Українська": "Створити резервну копію мода",
    "Polski": "Utwórz kopię zapasową moda",
    "Deutsch": "Mod-Backup erstellen",
    "Français": "Sauvegarder le mod",
    "Español": "Crear copia de seguridad",
    "Português": "Criar backup do mod",
    "Italiano": "Crea backup del mod",
    "中文": "创建修改版备份",
    "日本語": "MODのバックアップ作成"
  },
  "Current mod version:": {
    "Русский": "Текущая версия мода:",
    "Українська": "Поточна версія мода:",
    "Polski": "Aktualna wersja moda:",
    "Deutsch": "Aktuelle Mod-Version:",
    "Français": "Version actuelle du mod :",
    "Español": "Versión actual del mod:",
    "Português": "Versão atual do mod:",
    "Italiano": "Versione attuale mod:",
    "中文": "当前修改版版本：",
    "日本語": "現在のMODバージョン:"
  },
  "Target repository:": {
    "Русский": "Целевой репозиторий:",
    "Українська": "Цільовий репозиторій:",
    "Polski": "Docelowe repozytorium:",
    "Deutsch": "Ziel-Repository:",
    "Français": "Dépôt cible :",
    "Español": "Repositorio destino:",
    "Português": "Repositório alvo:",
    "Italiano": "Repository di destinazione:",
    "中文": "目标仓库：",
    "日本語": "対象リポジトリ:"
  },
  "Settings saved.": {
    "Русский": "Настройки репозитория сохранены.",
    "Українська": "Налаштування репозиторію збережено.",
    "Polski": "Zapisano ustawienia repozytorium.",
    "Deutsch": "Repository-Einstellungen gespeichert.",
    "Français": "Paramètres enregistrés.",
    "Español": "Configuración guardada.",
    "Português": "Configurações salvas.",
    "Italiano": "Impostazioni salvate.",
    "中文": "仓库设置已保存。",
    "日本語": "リポジトリ設定を保存しました。"
  },
  "Checking releases for": {
    "Русский": "Проверка релизов для",
    "Українська": "Перевірка релізів для",
    "Polski": "Sprawdzanie wydań dla",
    "Deutsch": "Prüfe Releases für",
    "Français": "Vérification des versions pour",
    "Español": "Comprobando versiones para",
    "Português": "Verificando lançamentos para",
    "Italiano": "Verifica rilasci per",
    "中文": "正在检查版本：",
    "日本語": "リリースを確認中:"
  },
  "No releases published yet.": {
    "Русский": "Релизы пока не опубликованы.",
    "Українська": "Релізи поки не опубліковані.",
    "Polski": "Brak opublikowanych wydań.",
    "Deutsch": "Noch keine Releases veröffentlicht.",
    "Français": "Aucune version publiée.",
    "Español": "Aún no hay versiones publicadas.",
    "Português": "Nenhum lançamento publicado.",
    "Italiano": "Nessun rilascio pubblicato.",
    "中文": "尚未发布任何版本。",
    "日本語": "リリースはまだ公開されていません。"
  },
  "Latest mod version is installed": {
    "Русский": "Установлена актуальная версия мода",
    "Українська": "Встановлено актуальну версію мода",
    "Polski": "Zainstalowano najnowszą wersję moda",
    "Deutsch": "Neueste Mod-Version ist installiert",
    "Français": "La dernière version du mod est installée",
    "Español": "Está instalada la última versión del mod",
    "Português": "A versão mais recente do mod está instalada",
    "Italiano": "È installata l'ultima versione del mod",
    "中文": "已安装最新修改版",
    "日本語": "最新のMODバージョンがインストールされています"
  },
  "New mod version available:": {
    "Русский": "Доступна новая версия мода:",
    "Українська": "Доступна нова версія мода:",
    "Polski": "Dostępna nowa wersja moda:",
    "Deutsch": "Neue Mod-Version verfügbar:",
    "Français": "Nouvelle version disponible :",
    "Español": "Nueva versión disponible:",
    "Português": "Nova versão disponível:",
    "Italiano": "Nuova versione disponibile:",
    "中文": "发现新版本：",
    "日本語": "新しいバージョンが利用可能:"
  },
  "Repository not created yet or unreachable:": {
    "Русский": "Репозиторий пока не создан или недоступен:",
    "Українська": "Репозиторій поки не створено або недоступний:",
    "Polski": "Repozytorium nie istnieje lub jest niedostępne:",
    "Deutsch": "Repository noch nicht erstellt oder unerreichbar:",
    "Français": "Dépôt introuvable ou inaccessible :",
    "Español": "Repositorio no creado o inaccesible:",
    "Português": "Repositório não criado ou inaccesível:",
    "Italiano": "Repository non creato o non raggiungibile:",
    "中文": "仓库尚未创建或无法访问：",
    "日本語": "リポジトリが未作成またはアクセス不可:"
  },
  "Checking upstream AdnanHodzic/auto-cpufreq...": {
    "Русский": "Проверка оригинального ядра AdnanHodzic/auto-cpufreq...",
    "Українська": "Перевірка оригінального ядра AdnanHodzic/auto-cpufreq...",
    "Polski": "Sprawdzanie oryginału AdnanHodzic/auto-cpufreq...",
    "Deutsch": "Prüfe Original-Kern AdnanHodzic/auto-cpufreq...",
    "Français": "Vérification du noyau AdnanHodzic/auto-cpufreq...",
    "Español": "Comprobando núcleo AdnanHodzic/auto-cpufreq...",
    "Português": "Verificando núcleo AdnanHodzic/auto-cpufreq...",
    "Italiano": "Verifica core AdnanHodzic/auto-cpufreq...",
    "中文": "正在检查原版核心 AdnanHodzic/auto-cpufreq...",
    "日本語": "オリジナルコア AdnanHodzic/auto-cpufreq を確認中..."
  },
  "Latest upstream version on GitHub:": {
    "Русский": "Последняя версия оригинала на GitHub:",
    "Українська": "Остання версія оригіналу на GitHub:",
    "Polski": "Najnowsza wersja oryginału na GitHub:",
    "Deutsch": "Neueste Original-Version auf GitHub:",
    "Français": "Dernière version originale sur GitHub :",
    "Español": "Última versión original en GitHub:",
    "Português": "Última versão original no GitHub:",
    "Italiano": "Ultima versione originale su GitHub:",
    "中文": "GitHub 上原版最新版本：",
    "日本語": "GitHub上のオリジナル最新版:"
  },
  "Backup saved to": {
    "Русский": "Резервная копия всех файлов мода сохранена в",
    "Українська": "Резервну копію всіх файлів мода збережено в",
    "Polski": "Kopia zapasowa plików moda zapisana w",
    "Deutsch": "Backup aller Mod-Dateien gespeichert unter",
    "Français": "Sauvegarde enregistrée dans",
    "Español": "Copia de seguridad guardada en",
    "Português": "Backup salvo em",
    "Italiano": "Backup salvato in",
    "中文": "所有修改版文件已备份至",
    "日本語": "MODファイルのバックアップを保存しました:"
  },
  "Upgrade Core (Keep Mod)": {
    "Русский": "Обновить ядро (сохранить мод)",
    "Українська": "Оновити ядро (зберегти мод)",
    "Polski": "Zaktualizuj rdzeń (zachowaj mod)",
    "Deutsch": "Kern aktualisieren (Mod behalten)",
    "Français": "Mettre à jour le noyau (garder mod)",
    "Español": "Actualizar núcleo (mantener mod)",
    "Português": "Atualizar núcleo (manter mod)",
    "Italiano": "Aggiorna core (mantieni mod)",
    "中文": "更新核心（保留修改版）",
    "日本語": "コアを更新（MODを保持）"
  },
  "Starting smart core upgrade...": {
    "Русский": "Запуск умного обновления ядра (с резервной копией мода)...",
    "Українська": "Запуск розумного оновлення ядра (з копією мода)...",
    "Polski": "Uruchamianie inteligentnej aktualizacji rdzenia...",
    "Deutsch": "Starte intelligentes Kern-Update...",
    "Français": "Lancement de la mise à jour du noyau...",
    "Español": "Iniciando actualización inteligente del núcleo...",
    "Português": "Iniciando atualização inteligente do núcleo...",
    "Italiano": "Avvio aggiornamento intelligente del core...",
    "中文": "正在启动核心智能更新（已备份修改版）...",
    "日本語": "スマートコア更新を開始しています..."
  },
  "Restore Mod Backup": {
    "Русский": "Восстановить резервную копию мода",
    "Українська": "Відновити резервну копію мода",
    "Polski": "Przywróć kopię zapasową moda",
    "Deutsch": "Mod-Backup wiederherstellen",
    "Français": "Restaurer la sauvegarde du mod",
    "Español": "Restaurar copia de seguridad",
    "Português": "Restaurar backup do mod",
    "Italiano": "Ripristina backup del mod",
    "中文": "恢复修改版备份",
    "日本語": "MODのバックアップを復元"
  },
  "Restoring mod from backup...": {
    "Русский": "Восстановление мода из резервной копии...",
    "Українська": "Відновлення мода з резервної копії...",
    "Polski": "Przywracanie moda z kopii zapasowej...",
    "Deutsch": "Stelle Mod aus Backup wieder her...",
    "Français": "Restauration du mod...",
    "Español": "Restaurando mod desde copia...",
    "Português": "Restaurando mod do backup...",
    "Italiano": "Ripristino del mod dal backup...",
    "中文": "正在从备份恢复修改版...",
    "日本語": "バックアップからMODを復元しています..."
  },
  "Restart Program": {
    "Русский": "Перезапустить программу",
    "Українська": "Перезапустити програму",
    "Polski": "Uruchom ponownie program",
    "Deutsch": "Programm neu starten",
    "Français": "Redémarrer le programme",
    "Español": "Reiniciar programa",
    "Português": "Reiniciar programa",
    "Italiano": "Riavvia programma",
    "中文": "重启程序",
    "日本語": "プログラムを再起動"
  },
  "Киберпанк HUD": {
    "Русский": "Киберпанк HUD",
    "Українська": "Кіберпанк HUD",
    "English": "Cyberpunk HUD",
    "Polski": "Cyberpunk HUD",
    "Deutsch": "Cyberpunk HUD",
    "Français": "Cyberpunk HUD",
    "Español": "Cyberpunk HUD",
    "Português": "Cyberpunk HUD",
    "Italiano": "Cyberpunk HUD",
    "中文": "赛博朋克 HUD",
    "日本語": "サイバーパンク HUD"
  },
  "ROG Gaming": {
    "Русский": "ROG Gaming",
    "Українська": "ROG Gaming",
    "English": "ROG Gaming",
    "Polski": "ROG Gaming",
    "Deutsch": "ROG Gaming",
    "Français": "ROG Gaming",
    "Español": "ROG Gaming",
    "Português": "ROG Gaming",
    "Italiano": "ROG Gaming",
    "中文": "ROG 电竞风",
    "日本語": "ROG ゲーミング"
  },
  "Матрица": {
    "Русский": "Матрица",
    "Українська": "Матриця",
    "English": "Matrix",
    "Polski": "Matrix",
    "Deutsch": "Matrix",
    "Français": "Matrix",
    "Español": "Matrix",
    "Português": "Matrix",
    "Italiano": "Matrix",
    "中文": "矩阵",
    "日本語": "マトリックス"
  },
  "Модерн (Glass UI)": {
    "Русский": "Модерн (Glass UI)",
    "Українська": "Модерн (Glass UI)",
    "English": "Modern (Glass UI)",
    "Polski": "Modern (Glass UI)",
    "Deutsch": "Modern (Glass UI)",
    "Français": "Moderne (Glass UI)",
    "Español": "Moderno (Glass UI)",
    "Português": "Moderno (Glass UI)",
    "Italiano": "Moderno (Glass UI)",
    "中文": "现代毛玻璃 (Glass UI)",
    "日本語": "モダン (Glass UI)"
  },
  "Модерн": {
    "Русский": "Модерн",
    "Українська": "Модерн",
    "English": "Modern",
    "Polski": "Modern",
    "Deutsch": "Modern",
    "Français": "Moderne",
    "Español": "Moderno",
    "Português": "Moderno",
    "Italiano": "Moderno",
    "中文": "现代风格",
    "日本語": "モダン"
  },
  "Неон": {
    "Русский": "Неон",
    "Українська": "Неон",
    "English": "Neon",
    "Polski": "Neon",
    "Deutsch": "Neon",
    "Français": "Néon",
    "Español": "Neón",
    "Português": "Néon",
    "Italiano": "Neon",
    "中文": "霓虹",
    "日本語": "ネオン"
  },
  "Рубин": {
    "Русский": "Рубин",
    "Українська": "Рубін",
    "English": "Ruby",
    "Polski": "Rubin",
    "Deutsch": "Rubin",
    "Français": "Rubis",
    "Español": "Rubí",
    "Português": "Rubi",
    "Italiano": "Rubino",
    "中文": "红宝石",
    "日本語": "ルビー"
  },
  "Сапфир": {
    "Русский": "Сапфир",
    "Українська": "Сапфір",
    "English": "Sapphire",
    "Polski": "Szafir",
    "Deutsch": "Saphir",
    "Français": "Saphir",
    "Español": "Zafiro",
    "Português": "Safira",
    "Italiano": "Zaffiro",
    "中文": "蓝宝石",
    "日本語": "サファイア"
  },
  "Карбон": {
    "Русский": "Карбон",
    "Українська": "Карбон",
    "English": "Carbon",
    "Polski": "Karbon",
    "Deutsch": "Carbon",
    "Français": "Carbone",
    "Español": "Carbono",
    "Português": "Carbono",
    "Italiano": "Carbonio",
    "中文": "碳纤维",
    "日本語": "カーボン"
  },
  "Киберпанк": {
    "Русский": "Киберпанк",
    "Українська": "Кіберпанк",
    "English": "Cyberpunk",
    "Polski": "Cyberpunk",
    "Deutsch": "Cyberpunk",
    "Français": "Cyberpunk",
    "Español": "Cyberpunk",
    "Português": "Cyberpunk",
    "Italiano": "Cyberpunk",
    "中文": "赛博朋克",
    "日本語": "サイバーパンク"
  },
  "Стандарт": {
    "Русский": "Стандарт",
    "Українська": "Стандарт",
    "English": "Standard",
    "Polski": "Standardowy",
    "Deutsch": "Standard",
    "Français": "Standard",
    "Español": "Estándar",
    "Português": "Padrão",
    "Italiano": "Standard",
    "中文": "标准",
    "日本語": "標準"
  }
}

ANY_TO_EN = {"По дефолту": "Default (Auto)", "За дефолтом": "Default (Auto)"}
for _k, _m in TRANSLATIONS.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values():
        ANY_TO_EN[_v] = _k

MENU_ICONS = {
    "Interface Skin": "🎨 ",
    "Refresh interval": "⏱ ",
    "Remove Daemon": "🗑 ",
    "Install Daemon": "⚙️ ",
    "Enable debug logging": "📋 ",
    "Disable debug logging": "🔕 ",
    "Debug log location": "📂 ",
    "About": "ℹ️ ",
}

def _detect_system_lang():
    loc = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "").lower()
    sys_map = {
        "ru": "Русский", "uk": "Українська", "en": "English",
        "pl": "Polski", "de": "Deutsch", "fr": "Français",
        "es": "Español", "pt": "Português", "it": "Italiano",
        "zh": "中文", "ja": "日本語"
    }
    return sys_map.get(loc[:2], "English")

state = {"lang": _detect_system_lang()}
if os.path.exists(CFG_LANG):
    try:
        _saved = open(CFG_LANG, encoding="utf-8").read().strip()
        if _saved in [c for c, _ in LANGUAGES]:
            state["lang"] = _saved
    except Exception:
        pass

def _map_text(txt):
    if not txt:
        return txt
    tg = state["lang"]
    if txt.startswith("🔄 "):
        w = "Updates" if tg == "English" else TRANSLATIONS.get("Updates", {}).get(tg, "Updates")
        try:
            u_st = __import__("update_ui").state
            suffix = f" (v{u_st['latest_tag']}!)" if u_st.get("has_update") else ""
        except Exception:
            suffix = ""
        return f"🔄 {w}{suffix}"

    s = txt.strip()
    en_k = ANY_TO_EN.get(s)
    if en_k and en_k in TRANSLATIONS:
        if tg in TRANSLATIONS[en_k]:
            return TRANSLATIONS[en_k][tg]
        if tg == "English":
            return en_k

    # Шаблонные строки с числами (MHz / МГц и интервалы)
    m_hz = re.match(r"^(\d+)\s*(MHz|МГц)\s*\((.+)\)$", s)
    if m_hz:
        num, _, mode = m_hz.groups()
        mhz_w = "МГц" if tg in ("Русский", "Українська") else "MHz"
        en_m = ANY_TO_EN.get(mode, mode)
        tr_m = en_m if tg == "English" else TRANSLATIONS.get(en_m, {}).get(tg, mode)
        return f"{num} {mhz_w} ({tr_m})"

    return txt

def _pst(lbl, txt):
    if not txt:
        return
    if "MHz" in txt or "°C" in txt or "GHz" in txt:
        return
    mapped = _map_text(txt)
    if mapped != txt:
        lbl.set_text(mapped)

def decorate_main_menu(menu):
    for item in menu.get_children():
        if not isinstance(item, Gtk.MenuItem):
            continue
        lbl = item.get_label() or ""
        if lbl.startswith("🔄 "):
            item.set_label(_map_text(lbl))
            continue
        clean = lbl.lstrip("🎨⏱🗑⚙️📋🔕📂ℹ️🌐 ").strip()
        en_k = ANY_TO_EN.get(clean)
        if en_k in MENU_ICONS:
            icon = MENU_ICONS[en_k]
            tr = _map_text(clean)
            if not tr.startswith(icon):
                item.set_label(icon + tr)
        if item.get_submenu():
            for sub_it in item.get_submenu().get_children():
                if isinstance(sub_it, Gtk.MenuItem):
                    sl = sub_it.get_label() or ""
                    if sl and not any(fl in sl for fl in ("🇷🇺", "🇺🇦", "🇬🇧", "🇵🇱", "🇩🇪", "🇫🇷", "🇪🇸", "🇵🇹", "🇮🇹", "🇨🇳", "🇯🇵")):
                        tr_s = _map_text(sl)
                        if tr_s != sl:
                            sub_it.set_label(tr_s)

def apply_lang_once():
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Frame):
                lbl = w.get_label()
                if lbl and lbl != _map_text(lbl):
                    w.set_label(_map_text(lbl))
            elif isinstance(w, Gtk.Button) and w.get_label():
                lbl = w.get_label()
                if lbl != _map_text(lbl):
                    w.set_label(_map_text(lbl))
            elif isinstance(w, Gtk.TreeView):
                for c in w.get_columns():
                    if c.get_title() != _map_text(c.get_title()):
                        c.set_title(_map_text(c.get_title()))
            elif isinstance(w, Gtk.Label):
                _pst(w, w.get_text())
            if isinstance(w, Gtk.Menu):
                decorate_main_menu(w)
                st.extend(w.get_children())
            elif isinstance(w, Gtk.MenuButton) and w.get_popup():
                decorate_main_menu(w.get_popup())
                st.extend(w.get_popup().get_children())
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return False

def set_lang(nl):
    state["lang"] = nl
    try:
        with open(CFG_LANG, "w", encoding="utf-8") as f:
            f.write(nl)
        os.chmod(CFG_LANG, 0o666)
    except Exception:
        pass
    apply_lang_once()

def inject_lang_menu(menu):
    if getattr(menu, "_lang_injected", False):
        return
    texts = [i.get_label() or "" for i in menu.get_children() if hasattr(i, "get_label")]
    if not any(x in t for t in texts for x in ("Интервал", "Refresh", "программе", "About", "Скин")):
        return
    menu._lang_injected = True
    menu._building_lang = True

    ri = Gtk.MenuItem(label="🌐 Язык / Language")
    sub = Gtk.Menu()
    grp = None
    for code, dl in LANGUAGES:
        it = Gtk.RadioMenuItem(label=dl, group=grp)
        if grp is None:
            grp = it
        if code == state["lang"]:
            it.set_active(True)
        it.connect("toggled", lambda x, c=code, m=menu: set_lang(c) if (x.get_active() and not getattr(m, "_building_lang", False)) else None)
        sub.append(it)

    menu._building_lang = False
    ri.set_submenu(sub)
    menu.insert(ri, 2)
    ri.show_all()
    GLib.timeout_add(150, apply_lang_once)

GLib.timeout_add(350, lambda: (apply_lang_once(), True)[1])

_orig_label_set_text = Gtk.Label.set_text
def _instant_set_text(self, text):
    if text and "MHz" not in text and "°C" not in text and "GHz" not in text:
        mapped = _map_text(text)
        if mapped != text:
            text = mapped
    _orig_label_set_text(self, text)

Gtk.Label.set_text = _instant_set_text

LANG_MENU_LABELS = {
    "Русский": "🌐 Язык / Language",
    "Українська": "🌐 Мова / Language",
    "English": "🌐 Language",
    "Polski": "🌐 Język / Language",
    "Deutsch": "🌐 Sprache / Language",
    "Français": "🌐 Langue / Language",
    "Español": "🌐 Idioma / Language",
    "Português": "🌐 Idioma / Language",
    "Italiano": "🌐 Lingua / Language",
    "中文": "🌐 语言 / Language",
    "日本語": "🌐 言語 / Language",
}

_prev_dec_lang = decorate_main_menu
def decorate_main_menu(menu):
    _prev_dec_lang(menu)
    for item in menu.get_children():
        if isinstance(item, Gtk.MenuItem):
            lbl = item.get_label() or ""
            if lbl.startswith("🌐 "):
                target_lbl = LANG_MENU_LABELS.get(state["lang"], "🌐 Language")
                if lbl != target_lbl:
                    item.set_label(target_lbl)

GUARD_TR = {
    "Smart Guard": {"Русский": "Умный контроль (Smart Guard)", "Українська": "Розумний контроль (Smart Guard)", "Polski": "Inteligentna ochrona (Smart Guard)", "Deutsch": "Smart Guard (Schutz)", "Français": "Protection intelligente", "Español": "Protección inteligente", "Português": "Proteção inteligente", "Italiano": "Protezione intelligente", "中文": "智能温控与场景", "日本語": "スマートガード"},
    "Thermal Guard": {"Русский": "Термозащита при перегреве", "Українська": "Термозахист при перегріві", "Polski": "Ochrona termiczna", "Deutsch": "Überhitzungsschutz", "Français": "Protection thermique", "Español": "Protección térmica", "Português": "Proteção térmica", "Italiano": "Protezione termica", "中文": "过热降频保护", "日本語": "過熱保護"},
    "AC / Battery Auto-Switch": {"Русский": "Авто-профиль (Сеть / Батарея)", "Українська": "Авто-профіль (Мережа / Батарея)", "Polski": "Auto-profil (Zasilacz / Bateria)", "Deutsch": "Auto-Profil (Netz / Akku)", "Français": "Profil auto (Secteur / Batterie)", "Español": "Perfil auto (Red / Batería)", "Português": "Perfil auto (Tomada / Bateria)", "Italiano": "Profilo auto (Rete / Batteria)", "中文": "电源/电池自动切换", "日本語": "電源/バッテリー自動切替"},
    "Game / Heavy Load Boost": {"Русский": "Авто-разгон в играх и нагрузке", "Українська": "Авто-розгін в іграх та навантаженні", "Polski": "Auto-boost w grach i obciążeniu", "Deutsch": "Auto-Boost bei Spielen / Last", "Français": "Boost auto en jeu / charge", "Español": "Boost auto en juegos / carga", "Português": "Boost auto em jogos / carga", "Italiano": "Boost auto in giochi / carico", "中文": "游戏/高负载自动超频", "日本語": "ゲーム/高負荷時自動ブースト"},
    "Status: Standby": {"Русский": "Статус: Мониторинг активен", "Українська": "Статус: Моніторинг активний", "Polski": "Status: Monitorowanie aktywne", "Deutsch": "Status: Überwachung aktiv", "Français": "Statut : Surveillance active", "Español": "Estado: Monitoreo activo", "Português": "Status: Monitoramento ativo", "Italiano": "Stato: Monitoraggio attivo", "中文": "状态：监控运行中", "日本語": "ステータス: 監視中"},
    "Status: Thermal Throttling!": {"Русский": "Статус: ⚠️ Сброс частоты (перегрев!)", "Українська": "Статус: ⚠️ Скидання частоти (перегрів!)", "Polski": "Status: ⚠️ Ochrona termiczna!", "Deutsch": "Status: ⚠️ Überhitzungsschutz aktiv!", "Français": "Statut : ⚠️ Protection thermique !", "Español": "Estado: ⚠️ ¡Protección térmica!", "Português": "Status: ⚠️ Proteção térmica!", "Italiano": "Stato: ⚠️ Protezione termica!", "中文": "状态：⚠️ 触发过热保护降频！", "日本語": "ステータス: ⚠️ 過熱保護作動中！"},
    "Status: Battery Eco Active": {"Русский": "Статус: 🔋 Режим батареи (Эко)", "Українська": "Статус: 🔋 Режим батареї (Еко)", "Polski": "Status: 🔋 Tryb baterii (Eko)", "Deutsch": "Status: 🔋 Akkumodus (Öko)", "Français": "Statut : 🔋 Mode batterie (Éco)", "Español": "Estado: 🔋 Modo batería (Eco)", "Português": "Status: 🔋 Modo bateria (Eco)", "Italiano": "Stato: 🔋 Modo batteria (Eco)", "中文": "状态：🔋 电池节能模式", "日本語": "ステータス: 🔋 バッテリー節電モード"},
    "Status: Game Boost Active": {"Русский": "Статус: 🚀 Игровой режим (Разгон)", "Українська": "Статус: 🚀 Ігровий режим (Розгін)", "Polski": "Status: 🚀 Tryb gry (Boost)", "Deutsch": "Status: 🚀 Spiele-Boost aktiv", "Français": "Statut : 🚀 Mode jeu (Boost)", "Español": "Estado: 🚀 Modo juego (Boost)", "Português": "Status: 🚀 Modo jogo (Boost)", "Italiano": "Stato: 🚀 Modo gioco (Boost)", "中文": "状态：🚀 游戏超频模式", "日本語": "ステータス: 🚀 ゲームブースト作動中"},
}
TRANSLATIONS.update(GUARD_TR)
for _k, _m in GUARD_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values(): ANY_TO_EN[_v] = _k

CHART_TR = {
    "Live Telemetry": {"Русский": "Телеметрия в реальном времени", "Українська": "Телеметрія в реальному часі", "Polski": "Telemetria na żywo", "Deutsch": "Echtzeit-Telemetrie", "Français": "Télémétrie en direct", "Español": "Telemetría en vivo", "Português": "Telemetria ao vivo", "Italiano": "Telemetria in tempo reale", "中文": "实时遥测曲线", "日本語": "リアルタイムテレメトリ"},
    "Freq": {"Русский": "Частота", "Українська": "Частота", "Polski": "Takt.", "Deutsch": "Takt", "Français": "Fréq.", "Español": "Frec.", "Português": "Freq.", "Italiano": "Freq.", "中文": "频率", "日本語": "周波数"},
    "Temp": {"Русский": "Темп.", "Українська": "Темп.", "Polski": "Temp.", "Deutsch": "Temp.", "Français": "Temp.", "Español": "Temp.", "Português": "Temp.", "Italiano": "Temp.", "中文": "温度", "日本語": "温度"},
    "Power": {"Русский": "Мощность", "Українська": "Потужність", "Polski": "Moc", "Deutsch": "Leistung", "Français": "Puissance", "Español": "Potencia", "Português": "Potência", "Italiano": "Potenza", "中文": "功耗", "日本語": "電力"},
}
TRANSLATIONS.update(CHART_TR)
for _k, _m in CHART_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values(): ANY_TO_EN[_v] = _k

PANEL_TR = {
    "Top Bar Indicator": {"Русский": "Индикатор верхней панели", "Українська": "Індикатор верхньої панелі", "Polski": "Wskaźnik górnego paska", "Deutsch": "Leisten-Indikator", "Français": "Indicateur barre supérieure", "Español": "Indicador barra superior", "Português": "Indicador barra superior", "Italiano": "Indicatore barra superiore", "中文": "顶栏指示器内容", "日本語": "トップバー表示項目"},
    "Show Frequency (GHz)": {"Русский": "Показывать частоту (GHz)", "Українська": "Показувати частоту (GHz)", "Polski": "Pokaż taktowanie (GHz)", "Deutsch": "Frequenz anzeigen (GHz)", "Français": "Afficher fréquence (GHz)", "Español": "Mostrar frecuencia (GHz)", "Português": "Mostrar frequência (GHz)", "Italiano": "Mostra frequenza (GHz)", "中文": "显示频率 (GHz)", "日本語": "周波数を表示 (GHz)"},
    "Show Temperature (°C)": {"Русский": "Показывать температуру (°C)", "Українська": "Показувати температуру (°C)", "Polski": "Pokaż temperaturę (°C)", "Deutsch": "Temperatur anzeigen (°C)", "Français": "Afficher température (°C)", "Español": "Mostrar temperatura (°C)", "Português": "Mostrar temperatura (°C)", "Italiano": "Mostra temperatura (°C)", "中文": "显示温度 (°C)", "日本語": "温度を表示 (°C)"},
    "Show Power (W)": {"Русский": "Показывать мощность (W)", "Українська": "Показувати потужність (W)", "Polski": "Pokaż moc (W)", "Deutsch": "Leistung anzeigen (W)", "Français": "Afficher puissance (W)", "Español": "Mostrar potencia (W)", "Português": "Mostrar potência (W)", "Italiano": "Mostra potenza (W)", "中文": "显示功耗 (W)", "日本語": "消費電力を表示 (W)"},
    "Show Load (%)": {"Русский": "Показывать загрузку (%)", "Українська": "Показувати завантаження (%)", "Polski": "Pokaż obciążenie (%)", "Deutsch": "Auslastung anzeigen (%)", "Français": "Afficher charge (%)", "Español": "Mostrar carga (%)", "Português": "Mostrar carga (%)", "Italiano": "Mostra carico (%)", "中文": "显示负载 (%)", "日本語": "負荷率を表示 (%)"},
}
TRANSLATIONS.update(PANEL_TR)
for _k, _m in PANEL_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values(): ANY_TO_EN[_v] = _k

AURORA_TR = {
    "Аврора Pro": {
        "Русский": "Аврора Pro", "Українська": "Аврора Pro",
        "English": "Aurora Pro", "Polski": "Aurora Pro",
        "Deutsch": "Aurora Pro", "Français": "Aurora Pro",
        "Español": "Aurora Pro", "Português": "Aurora Pro",
        "Italiano": "Aurora Pro", "中文": "极光 Pro",
        "日本語": "オーロラ Pro"
    }
}
TRANSLATIONS.update(AURORA_TR)
ANY_TO_EN["Аврора Pro"] = "Аврора Pro"
for _v in AURORA_TR["Аврора Pro"].values():
    ANY_TO_EN[_v] = "Аврора Pro"

AURORA_TR = {
    "Аврора Pro": {
        "Русский": "Аврора Pro", "Українська": "Аврора Pro", "English": "Aurora Pro",
        "Polski": "Aurora Pro", "Deutsch": "Aurora Pro", "Français": "Aurora Pro",
        "Español": "Aurora Pro", "Português": "Aurora Pro", "Italiano": "Aurora Pro",
        "中文": "极光 Pro", "日本語": "オーロラ Pro"
    }
}
TRANSLATIONS.update(AURORA_TR)
ANY_TO_EN["Аврора Pro"] = "Аврора Pro"
for _v in AURORA_TR["Аврора Pro"].values():
    ANY_TO_EN[_v] = "Аврора Pro"

def _sync_full_dynamic_widgets():
    try:
        __import__("freq_ui").refresh_freq_buttons_lang()
    except Exception:
        pass
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Frame):
                lbl = w.get_label() or ""
                if lbl.startswith("🛡️ "):
                    w.set_label("🛡️ " + _map_text("Smart Guard"))
                elif lbl.startswith("📈 "):
                    w.set_label("📈 " + _map_text("Live Telemetry"))
            elif isinstance(w, Gtk.CheckButton):
                lbl = w.get_label() or ""
                tr_l = _map_text(lbl)
                if tr_l != lbl:
                    w.set_label(tr_l)
            if hasattr(w, "get_children"):
                st.extend(w.get_children())

_prev_set_lang_full = set_lang
def set_lang(nl):
    _prev_set_lang_full(nl)
    _sync_full_dynamic_widgets()

GLib.timeout_add(300, lambda: (_sync_full_dynamic_widgets(), False)[1])

MIN_MID_MAX_TR = {
    "Min": {"Русский": "Мин", "Українська": "Мін", "Polski": "Min", "Deutsch": "Min", "Français": "Min", "Español": "Mín", "Português": "Mín", "Italiano": "Min", "中文": "最小", "日本語": "最小"},
    "Mid": {"Русский": "База", "Українська": "База", "Polski": "Baza", "Deutsch": "Basis", "Français": "Base", "Español": "Base", "Português": "Base", "Italiano": "Base", "中文": "基准", "日本語": "基準"},
    "Max": {"Русский": "Макс", "Українська": "Макс", "Polski": "Maks", "Deutsch": "Max", "Français": "Max", "Español": "Máx", "Português": "Máx", "Italiano": "Max", "中文": "最大", "日本語": "最大"},
}
TRANSLATIONS.update(MIN_MID_MAX_TR)

_prev_map_cfg = _map_text
def _map_text(txt):
    if not txt:
        return txt
    tg = state["lang"]
    if txt.startswith("Configuration file:"):
        cfg_w = "Configuration file:" if tg == "English" else TRANSLATIONS.get("Configuration file:", {}).get(tg, "Configuration file:")
        return txt.replace("Configuration file:", cfg_w, 1)
    # Перевод кнопок частот 800 MHz (Эко / Eco / Öko) и т.д.
    m = re.match(r"^(\d+)\s*(MHz|МГц)\s*\((.+)\)$", txt.strip())
    if m:
        num, _, mode = m.groups()
        mhz_w = "МГц" if tg in ("Русский", "Українська") else "MHz"
        en_m = ANY_TO_EN.get(mode, mode)
        tr_m = en_m if tg == "English" else TRANSLATIONS.get(en_m, {}).get(tg, mode)
        return f"{num} {mhz_w} ({tr_m})"
    return _prev_map_cfg(txt)

def _sync_full_dynamic_widgets():
    tg = state["lang"]
    mhz_w = "МГц" if tg in ("Русский", "Українська") else "MHz"
    w_min = "Min" if tg == "English" else MIN_MID_MAX_TR["Min"].get(tg, "Min")
    w_mid = "Mid" if tg == "English" else MIN_MID_MAX_TR["Mid"].get(tg, "Mid")
    w_max = "Max" if tg == "English" else MIN_MID_MAX_TR["Max"].get(tg, "Max")

    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.Frame):
                lbl = w.get_label() or ""
                if lbl.startswith("🛡️ "):
                    w.set_label("🛡️ " + _map_text("Smart Guard"))
                elif lbl.startswith("📈 "):
                    w.set_label("📈 " + _map_text("Live Telemetry"))
            elif isinstance(w, Gtk.RadioButton):
                lbl = w.get_label() or ""
                tr_l = _map_text(lbl)
                if tr_l != lbl:
                    w.set_label(tr_l)
            elif isinstance(w, Gtk.CheckButton):
                lbl = w.get_label() or ""
                tr_l = _map_text(lbl)
                if tr_l != lbl:
                    w.set_label(tr_l)
            elif isinstance(w, Gtk.Label):
                t = w.get_text() or ""
                if " | Min:" in t or " | Мин:" in t or " | Мін:" in t or " | 最小:" in t:
                    cpu_part = t.split(" | ")[0]
                    w.set_markup(
                        f"<b>{cpu_part}</b>  |  "
                        f"<span foreground='#38bdf8'>{w_min}: 800 {mhz_w}</span>  ·  "
                        f"<span foreground='#34d399'>{w_mid}: 1400 {mhz_w}</span>  ·  "
                        f"<span foreground='#fb923c'>{w_max}: 2300 {mhz_w}</span>"
                    )
            if hasattr(w, "get_children"):
                st.extend(w.get_children())

GLib.timeout_add(300, lambda: (_sync_full_dynamic_widgets(), False)[1])


_in_sync = False
def _safe_sync_widgets():
    global _in_sync
    if _in_sync:
        return
    _in_sync = True
    try:
        _sync_full_dynamic_widgets()
    except Exception:
        pass
    finally:
        _in_sync = False

_prev_set_lang_safe = set_lang
def set_lang(nl):
    _prev_set_lang_safe(nl)
    GLib.idle_add(_safe_sync_widgets)


_MODE_WORDS = {
    "Eco": {"Русский": "Эко", "Українська": "Еко", "English": "Eco", "Polski": "Eko", "Deutsch": "Öko", "Français": "Éco", "Español": "Eco", "Português": "Eco", "Italiano": "Eco", "中文": "节能", "日本語": "エコ"},
    "Standard": {"Русский": "Стандарт", "Українська": "Стандарт", "English": "Standard", "Polski": "Standard", "Deutsch": "Standard", "Français": "Standard", "Español": "Estándar", "Português": "Padrão", "Italiano": "Standard", "中文": "标准", "日本語": "標準"},
    "Overclock": {"Русский": "Разгон", "Українська": "Розгін", "English": "Overclock", "Polski": "Podkręcanie", "Deutsch": "Übertaktung", "Français": "Overclocking", "Español": "Overclock", "Português": "Overclock", "Italiano": "Overclock", "中文": "超频", "日本語": "オーバークロック"},
}
_REV_MODE = {v: k for k, d in _MODE_WORDS.items() for v in d.values()}

_prev_sync_w = _sync_full_dynamic_widgets
def _sync_full_dynamic_widgets():
    _prev_sync_w()
    tg = state["lang"]
    mhz_w = "МГц" if tg in ("Русский", "Українська") else "MHz"
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.RadioButton):
                lbl = (w.get_label() or "").strip()
                if "(" in lbl and lbl.endswith(")"):
                    left, right = lbl.rsplit("(", 1)
                    num = "".join(c for c in left if c.isdigit())
                    m_raw = right[:-1].strip()
                    en_m = _REV_MODE.get(m_raw, m_raw)
                    if num and en_m in _MODE_WORDS:
                        w.set_label(f"{num} {mhz_w} ({_MODE_WORDS[en_m].get(tg, en_m)})")
                elif lbl in ("По дефолту (Авто)", "Default (Auto)", "За замовчуванням (Авто)", "Domyślnie (Auto)", "Standard (Auto)", "Par défaut (Auto)", "Por defecto (Auto)", "Padrão (Auto)", "Predefinito (Auto)", "默认 (自动)", "デフォルト (自動)"):
                    w.set_label(_map_text("Default (Auto)"))
            if hasattr(w, "get_children"):
                st.extend(w.get_children())

_prev_set_lang_v2 = set_lang
def set_lang(nl):
    _prev_set_lang_v2(nl)
    GLib.timeout_add(60, lambda: (_safe_sync_widgets(), False)[1])

GLib.timeout_add(450, lambda: (_safe_sync_widgets(), False)[1])



def _force_tr_freq_buttons():
    tg = state["lang"]
    mhz_w = "МГц" if tg in ("Русский", "Українська") else "MHz"
    m_map = {
        "Eco": {"Русский": "Эко", "Українська": "Еко", "English": "Eco", "Polski": "Eko", "Deutsch": "Öko", "Français": "Éco", "Español": "Eco", "Português": "Eco", "Italiano": "Eco", "中文": "节能", "日本語": "エコ"},
        "Standard": {"Русский": "Стандарт", "Українська": "Стандарт", "English": "Standard", "Polski": "Standard", "Deutsch": "Standard", "Français": "Standard", "Español": "Estándar", "Português": "Padrão", "Italiano": "Standard", "中文": "标准", "日本語": "標準"},
        "Overclock": {"Русский": "Разгон", "Українська": "Розгін", "English": "Overclock", "Polski": "Podkręcanie", "Deutsch": "Übertaktung", "Français": "Overclocking", "Español": "Overclock", "Português": "Overclock", "Italiano": "Overclock", "中文": "超频", "日本語": "オーバークロック"},
    }
    rev = {v: k for k, d in m_map.items() for v in d.values()}
    for win in Gtk.Window.list_toplevels():
        st = [win]
        while st:
            w = st.pop()
            if isinstance(w, Gtk.RadioButton):
                lbl = (w.get_label() or "").strip()
                if "(" in lbl and lbl.endswith(")"):
                    left, right = lbl.rsplit("(", 1)
                    num = "".join(c for c in left if c.isdigit())
                    m_raw = right[:-1].strip()
                    if num:
                        en_m = rev.get(m_raw, m_raw)
                        if en_m in m_map:
                            new_l = f"{num} {mhz_w} ({m_map[en_m].get(tg, en_m)})"
                            if lbl != new_l:
                                w.set_label(new_l)
                    elif any(k in left for k in ("По дефолту", "Default", "За замовчуванням", "Domyślnie", "Par défaut", "Por defecto", "Padrão", "Predefinito", "默认", "デフォルト")):
                        new_a = _map_text("Default (Auto)")
                        if lbl != new_a:
                            w.set_label(new_a)
            if hasattr(w, "get_children"):
                st.extend(w.get_children())
    return True

GLib.timeout_add(450, _force_tr_freq_buttons)

ANY_TO_EN["Standard"] = "Standard"
TRANSLATIONS["Standard"] = {
    "Русский": "Стандарт", "Українська": "Стандарт", "English": "Standard",
    "Polski": "Standard", "Deutsch": "Standard", "Français": "Standard",
    "Español": "Estándar", "Português": "Padrão", "Italiano": "Standard",
    "中文": "标准", "日本語": "標準"
}

GOV_OVERRIDE_TR = {
    "Governor Override": {
        "Русский": "Режим управления ЦП", "Українська": "Режим керування ЦП",
        "English": "Governor Override", "Polski": "Tryb zarządcy CPU",
        "Deutsch": "Governor-Steuerung", "Français": "Mode gouverneur CPU",
        "Español": "Modo gobernador CPU", "Português": "Modo governador CPU",
        "Italiano": "Modalità governor CPU", "中文": "调度器模式", "日本語": "ガバナー制御"
    }
}
TRANSLATIONS.update(GOV_OVERRIDE_TR)
ANY_TO_EN["Governor Override"] = "Governor Override"
for _v in GOV_OVERRIDE_TR["Governor Override"].values():
    ANY_TO_EN[_v] = "Governor Override"

EXP_TR = {
    "Experimental Settings": {
        "Русский": "Экспериментальные настройки", "Українська": "Експериментальні налаштування",
        "English": "Experimental Settings", "Polski": "Ustawienia eksperymentalne",
        "Deutsch": "Experimentelle Einstellungen", "Français": "Paramètres expérimentaux",
        "Español": "Configuración experimental", "Português": "Configurações experimentais",
        "Italiano": "Impostazioni sperimentali", "中文": "实验性设置", "日本語": "実験的設定"
    },
    "CPU Frequency Control": {
        "Русский": "Управление частотой процессора", "Українська": "Керування частотою процесора",
        "English": "CPU Frequency Control", "Polski": "Sterowanie częstotliwością CPU",
        "Deutsch": "CPU-Frequenzsteuerung", "Français": "Contrôle fréquence CPU",
        "Español": "Control de frecuencia CPU", "Português": "Controlo de frequência CPU",
        "Italiano": "Controllo frequenza CPU", "中文": "处理器频率控制", "日本語": "CPU周波数制御"
    }
}
TRANSLATIONS.update(EXP_TR)
ANY_TO_EN["Experimental Settings"] = "Experimental Settings"
ANY_TO_EN["CPU Frequency Control"] = "CPU Frequency Control"
for _k, _m in EXP_TR.items():
    for _v in _m.values():
        ANY_TO_EN[_v] = _k

_EMOJI_PREFIXES = ("📊 ", "🧪 ", "🎨 ", "🌐 ", "🔄 ", "ℹ️ ")

_prev_map_emoji = _map_text
def _map_text(txt):
    if not txt:
        return txt
    for pref in _EMOJI_PREFIXES:
        if txt.startswith(pref):
            body = txt[len(pref):]
            return pref + _prev_map_emoji(body)
    return _prev_map_emoji(txt)

EXP_WARN_TR = {
    "Experimental Warning Title": {
        "Русский": "⚠️ Внимание: Экспериментальный режим",
        "Українська": "⚠️ Увага: Експериментальний режим",
        "English": "⚠️ Warning: Experimental Mode",
        "Polski": "⚠️ Uwaga: Tryb eksperymentalny",
        "Deutsch": "⚠️ Warnung: Experimenteller Modus",
        "Français": "⚠️ Attention : Mode expérimental",
        "Español": "⚠️ Advertencia: Modo experimental",
        "Português": "⚠️ Aviso: Modo experimental",
        "Italiano": "⚠️ Avviso: Modalità sperimentale",
        "中文": "⚠️ 警告：实验性模式",
        "日本語": "⚠️ 警告：実験的モード"
    },
    "Experimental Warning Body": {
        "Русский": "Вы включаете экспериментальное управление частотами и режимами процессора.\n\nВключая и настраивая эти режимы, вы подтверждаете, что действуете на свой страх и риск и берёте на себя полную ответственность за стабильность работы системы, температурный режим и сохранность оборудования.",
        "Українська": "Ви вмикаєте експериментальне керування частотами та режимами процесора.\n\nВмикаючи та налаштовуючи ці режими, ви підтверджуєте, що дієте на власний ризик і берете на себе повну відповідальність за стабільність роботи системи та обладнання.",
        "English": "You are enabling experimental CPU frequency and power profile controls.\n\nBy enabling and configuring these modes, you acknowledge that you do so at your own risk and assume full responsibility for system stability, thermal behavior, and hardware safety.",
        "Polski": "Włączasz eksperymentalne sterowanie częstotliwością i trybami procesora.\n\nWłączając i konfigurując te tryby, potwierdzasz, że robisz to na własne ryzyko i bierzesz pełną odpowiedzialność za stabilność systemu oraz bezpieczeństwo sprzętu.",
        "Deutsch": "Sie aktivieren die experimentelle Steuerung von CPU-Frequenzen und Leistungsprofilen.\n\nDurch das Aktivieren und Konfigurieren dieser Modi übernehmen Sie die volle Verantwortung für Systemstabilität, Temperaturentwicklung und Hardwaresicherheit.",
        "Français": "Vous activez le contrôle expérimental des fréquences et profils du processeur.\n\nEn activant et configurant ces modes, vous assumez l'entière responsabilité de la stabilité du système et de la sécurité de votre matériel.",
        "Español": "Está activando el control experimental de frecuencias y perfiles del procesador.\n\nAl activar y configurar estos modos, asume toda la responsabilidad por la estabilidad del sistema y la seguridad de su hardware.",
        "Português": "Você está ativando o controle experimental de frequências e perfis do processador.\n\nAo ativar e configurar esses modos, você assume total responsabilidade pela estabilidade do sistema e segurança do hardware.",
        "Italiano": "Stai attivando il controllo sperimentale delle frequenze e dei profili della CPU.\n\nAttivando e configurando queste modalità, ti assumi la piena responsabilità della stabilità del sistema e della sicurezza dell'hardware.",
        "中文": "您正在启用实验性处理器频率与功耗模式控制。\n\n启用并配置这些模式即表示您自愿承担所有风险，并对系统稳定性、温控及硬件安全负全部责任。",
        "日本語": "実験的なCPU周波数および動作モード制御を有効にしようとしています。\n\nこれらのモードを有効化・設定することにより、システムの安定性、温度管理、およびハードウェアの安全性についてご自身が全責任を負うことに同意したものとみなされます。"
    },
    "Accept Risk": {
        "Русский": "Принимаю ответственность", "Українська": "Приймаю відповідальність",
        "English": "I Accept Responsibility", "Polski": "Akceptuję odpowiedzialność",
        "Deutsch": "Verantwortung übernehmen", "Français": "J'accepte la responsabilité",
        "Español": "Acepto la responsabilidad", "Português": "Aceito a responsabilidade",
        "Italiano": "Accetto la responsabilità", "中文": "我承担全部责任", "日本語": "自己責任で有効にする"
    },
    "Cancel": {
        "Русский": "Отмена", "Українська": "Скасувати", "English": "Cancel",
        "Polski": "Anuluj", "Deutsch": "Abbrechen", "Français": "Annuler",
        "Español": "Cancelar", "Português": "Cancelar", "Italiano": "Annulla",
        "中文": "取消", "日本語": "キャンセル"
    }
}
TRANSLATIONS.update(EXP_WARN_TR)
for _k, _m in EXP_WARN_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values():
        ANY_TO_EN[_v] = _k

PANEL_EXT_TR = {
    "Show Mini Charts": {"Русский": "Показывать мини-графики", "Українська": "Показувати міні-графіки", "English": "Show Mini Charts", "Polski": "Pokaż mini-wykresy", "Deutsch": "Mini-Diagramme anzeigen", "Français": "Afficher mini-graphiques", "Español": "Mostrar mini-gráficos", "Português": "Mostrar mini-gráficos", "Italiano": "Mostra mini-grafici", "中文": "显示迷你图表", "日本語": "ミニグラフを表示"},
    "Position: Left": {"Русский": "Позиция: Слева", "Українська": "Позиція: Ліворуч", "English": "Position: Left", "Polski": "Pozycja: Po lewej", "Deutsch": "Position: Links", "Français": "Position : À gauche", "Español": "Posición: Izquierda", "Português": "Posição: Esquerda", "Italiano": "Posizione: A sinistra", "中文": "位置：左侧", "日本語": "位置：左"},
    "Position: Center": {"Русский": "Позиция: По центру", "Українська": "Позиція: По центру", "English": "Position: Center", "Polski": "Pozycja: Na środku", "Deutsch": "Position: Mitte", "Français": "Position : Au centre", "Español": "Posición: Centro", "Português": "Posição: Centro", "Italiano": "Posizione: Al centro", "中文": "位置：居中", "日本語": "位置：中央"},
    "Position: Right": {"Русский": "Позиция: Справа", "Українська": "Позиція: Праворуч", "English": "Position: Right", "Polski": "Pozycja: Po prawej", "Deutsch": "Position: Rechts", "Français": "Position : À droite", "Español": "Posición: Derecha", "Português": "Posição: Direita", "Italiano": "Posizione: A destra", "中文": "位置：右侧", "日本語": "位置：右"},
}
TRANSLATIONS.update(PANEL_EXT_TR)
for _k, _m in PANEL_EXT_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values(): ANY_TO_EN[_v] = _k

WIDGET_VIS_TR = {
    "Show Top Bar Widget": {
        "Русский": "Показывать виджет на панели", "Українська": "Показувати віджет на панелі",
        "English": "Show Top Bar Widget", "Polski": "Pokaż widżet na pasku",
        "Deutsch": "Leisten-Widget anzeigen", "Français": "Afficher le widget",
        "Español": "Mostrar widget en barra", "Português": "Mostrar widget na barra",
        "Italiano": "Mostra widget sulla barra", "中文": "显示顶栏小组件", "日本語": "トップバーウィジェットを表示"
    }
}
TRANSLATIONS.update(WIDGET_VIS_TR)
ANY_TO_EN["Show Top Bar Widget"] = "Show Top Bar Widget"
for _v in WIDGET_VIS_TR["Show Top Bar Widget"].values():
    ANY_TO_EN[_v] = "Show Top Bar Widget"

FALLOUT_TR = {
    "Fallout (Pip-Boy)": {
        "Русский": "Fallout (Pip-Boy)", "Українська": "Fallout (Pip-Boy)",
        "English": "Fallout (Pip-Boy)", "Polski": "Fallout (Pip-Boy)",
        "Deutsch": "Fallout (Pip-Boy)", "Français": "Fallout (Pip-Boy)",
        "Español": "Fallout (Pip-Boy)", "Português": "Fallout (Pip-Boy)",
        "Italiano": "Fallout (Pip-Boy)", "中文": "辐射 (Pip-Boy)",
        "日本語": "フォールアウト (Pip-Boy)"
    }
}
TRANSLATIONS.update(FALLOUT_TR)
ANY_TO_EN["Fallout (Pip-Boy)"] = "Fallout (Pip-Boy)"
for _v in FALLOUT_TR["Fallout (Pip-Boy)"].values():
    ANY_TO_EN[_v] = "Fallout (Pip-Boy)"

SEC_TR = {
    "1 second": {
        "Русский": "1 секунда", "Українська": "1 секунда", "English": "1 second",
        "Polski": "1 sekunda", "Deutsch": "1 Sekunde", "Français": "1 seconde",
        "Español": "1 segundo", "Português": "1 segundo", "Italiano": "1 secondo",
        "中文": "1 秒", "日本語": "1 秒"
    },
    "2 seconds": {
        "Русский": "2 секунды", "Українська": "2 секунди", "English": "2 seconds",
        "Polski": "2 sekundy", "Deutsch": "2 Sekunden", "Français": "2 secondes",
        "Español": "2 segundos", "Português": "2 segundos", "Italiano": "2 secondi",
        "中文": "2 秒", "日本語": "2 秒"
    },
    "5 seconds": {
        "Русский": "5 секунд", "Українська": "5 секунд", "English": "5 seconds",
        "Polski": "5 sekund", "Deutsch": "5 Sekunden", "Français": "5 secondes",
        "Español": "5 segundos", "Português": "5 segundos", "Italiano": "5 secondi",
        "中文": "5 秒", "日本語": "5 秒"
    }
}
TRANSLATIONS.update(SEC_TR)
for _k, _m in SEC_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values():
        ANY_TO_EN[_v] = _k

PRO_TOOLS_TR = {
    "CPU Stress Test (30s)": {"Русский": "🔥 Тест нагрузки ЦП (30 сек)", "Українська": "🔥 Тест навантаження ЦП (30 сек)", "English": "🔥 CPU Stress Test (30s)", "Polski": "🔥 Test obciążenia CPU (30s)", "Deutsch": "🔥 CPU-Stresstest (30s)", "Français": "🔥 Test de charge CPU (30s)", "Español": "🔥 Prueba de estrés CPU (30s)", "Português": "🔥 Teste de estresse CPU (30s)", "Italiano": "🔥 Stress test CPU (30s)", "中文": "🔥 处理器压力测试 (30秒)", "日本語": "🔥 CPU負荷テスト (30秒)"},
    "Stop Stress Test": {"Русский": "⏹ Остановить тест ЦП", "Українська": "⏹ Зупинити тест ЦП", "English": "⏹ Stop Stress Test", "Polski": "⏹ Zatrzymaj test CPU", "Deutsch": "⏹ Stresstest stoppen", "Français": "⏹ Arrêter le test", "Español": "⏹ Detener prueba", "Português": "⏹ Parar teste", "Italiano": "⏹ Ferma test", "中文": "⏹ 停止压力测试", "日本語": "⏹ 負荷テスト停止"},
    "App Rules Auto-Turbo": {"Русский": "Авто-турбо для игр и рендера", "Українська": "Авто-турбо для ігор та рендеру", "English": "Auto-Turbo for Games & Render", "Polski": "Auto-Turbo dla gier i renderu", "Deutsch": "Auto-Turbo für Spiele & Render", "Français": "Auto-Turbo jeux et rendu", "Español": "Auto-Turbo juegos y render", "Português": "Auto-Turbo jogos e render", "Italiano": "Auto-Turbo giochi e render", "中文": "游戏与渲染自动加速", "日本語": "ゲーム・描画自動ターボ"},
    "Thermal Desktop Alerts": {"Русский": "Уведомления о перегреве на экран", "Українська": "Сповіщення про перегрів", "English": "Thermal Desktop Alerts", "Polski": "Powiadomienia o przegrzaniu", "Deutsch": "Überhitzungs-Benachrichtigungen", "Français": "Alertes de surchauffe", "Español": "Alertas de sobrecalentamiento", "Português": "Alertas de superaquecimento", "Italiano": "Avvisi di surriscaldamento", "中文": "过热桌面通知", "日本語": "過熱デスクトップ通知"},
    "Export Telemetry Report": {"Русский": "💾 Сохранить отчёт телеметрии", "Українська": "💾 Зберегти звіт телеметрії", "English": "💾 Export Telemetry Report", "Polski": "💾 Eksportuj raport telemetrii", "Deutsch": "💾 Telemetriebericht speichern", "Français": "💾 Exporter le rapport", "Español": "💾 Exportar informe", "Português": "💾 Exportar relatório", "Italiano": "💾 Esporta report", "中文": "💾 导出遥测报告", "日本語": "💾 テレメトリレポート保存"},
    "Report Saved": {"Русский": "Отчёт сохранён:", "Українська": "Звіт збережено:", "English": "Report saved:", "Polski": "Zapisano raport:", "Deutsch": "Bericht gespeichert:", "Français": "Rapport enregistré :", "Español": "Informe guardado:", "Português": "Relatório salvo:", "Italiano": "Report salvato:", "中文": "报告已保存：", "日本語": "レポートを保存しました："},
}
TRANSLATIONS.update(PRO_TOOLS_TR)
for _k, _m in PRO_TOOLS_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values(): ANY_TO_EN[_v] = _k

EXP_DETAILS_TR = {
    "App Rules Title": {"Русский": "🎮 Авто-турбо для игр и рендера", "English": "🎮 Auto-Turbo for Games & Render"},
    "App Rules Body": {
        "Русский": "Эта функция в фоне отслеживает запуск ресурсоёмких программ и игр (Steam, Lutris, Wine, Blender, OBS, FFmpeg, Kdenlive) и автоматически переводит процессор в режим максимальной производительности.\n\nПосле закрытия игры процессор автоматически вернётся в обычный режим. Включить эту функцию?",
        "English": "This feature monitors resource-intensive apps and games (Steam, Lutris, Wine, Blender, OBS, FFmpeg, Kdenlive) and automatically switches the CPU to Performance mode.\n\nWhen the app closes, the CPU returns to normal mode. Enable this feature?"
    },
    "Stress Test Title": {"Русский": "🔥 Тест стабильности и нагрузки ЦП (30 сек)", "English": "🔥 CPU Stability & Stress Test (30s)"},
    "Stress Test Body": {
        "Русский": "Внимание! Сейчас все ядра процессора будут загружены на 100% в течение 30 секунд для проверки системы охлаждения, частот и питания.\n\nВ целях безопасности тест автоматически прервётся, если температура достигнет 88 °C. Вы берёте на себя ответственность и подтверждаете запуск теста?",
        "English": "Warning! All CPU cores will be loaded to 100% for 30 seconds to test cooling, clock speeds, and power delivery.\n\nFor safety, the test will automatically abort if temperature reaches 88 °C. Do you accept responsibility and start the test?"
    },
    "Confirm Enable": {"Русский": "Подтвердить и включить", "English": "Confirm & Enable"}
}
TRANSLATIONS.update(EXP_DETAILS_TR)
for _k, _m in EXP_DETAILS_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values(): ANY_TO_EN[_v] = _k

HELP_MENU_TR = {
    "User Guide": {
        "Русский": "📖 Справка и руководство", "Українська": "📖 Довідка та посібник",
        "English": "📖 User Guide & Help", "Polski": "📖 Pomoc i instrukcja",
        "Deutsch": "📖 Hilfe & Benutzerhandbuch", "Français": "📖 Aide et guide d'utilisation",
        "Español": "📖 Ayuda y guía de usuario", "Português": "📖 Ajuda e guia do usuário",
        "Italiano": "📖 Guida utente e aiuto", "中文": "📖 帮助与使用指南", "日本語": "📖 ヘルプとユーザーガイド"
    }
}
TRANSLATIONS.update(HELP_MENU_TR)
ANY_TO_EN["User Guide"] = "User Guide"
for _v in HELP_MENU_TR["User Guide"].values():
    ANY_TO_EN[_v] = "User Guide"

EXP_DETAILS_ALL_TR = {
    "App Rules Title": {
        "Русский": "🎮 Авто-турбо для игр и рендера", "Українська": "🎮 Авто-турбо для ігор та рендеру",
        "English": "🎮 Auto-Turbo for Games & Render", "Polski": "🎮 Auto-Turbo dla gier i renderu",
        "Deutsch": "🎮 Auto-Turbo für Spiele & Render", "Français": "🎮 Auto-Turbo jeux et rendu",
        "Español": "🎮 Auto-Turbo juegos y render", "Português": "🎮 Auto-Turbo jogos e render",
        "Italiano": "🎮 Auto-Turbo giochi e render", "中文": "🎮 游戏与渲染自动加速", "日本語": "🎮 ゲーム・描画自動ターボ"
    },
    "App Rules Body": {
        "Русский": "Функция отслеживает запуск игр и ресурсоёмких программ (Steam, Lutris, Wine, Blender, OBS, FFmpeg, Kdenlive) и автоматически включает режим максимальной производительности.\n\nПосле закрытия программы процессор вернётся в обычный режим. Включить?",
        "Українська": "Функція відстежує запуск ігор та ресурсомістких програм (Steam, Lutris, Wine, Blender, OBS, FFmpeg, Kdenlive) і автоматично вмикає режим максимальної продуктивності.\n\nПісля закриття програми процесор повернеться у звичайний режим. Увімкнути?",
        "English": "Monitors resource-intensive apps and games (Steam, Lutris, Wine, Blender, OBS, FFmpeg, Kdenlive) and automatically switches CPU to Performance mode.\n\nWhen the app closes, CPU returns to normal mode. Enable?",
        "Polski": "Monitoruje gry i wymagające programy (Steam, Blender, OBS, FFmpeg) i automatycznie włącza tryb wysokiej wydajności. Włączyć?",
        "Deutsch": "Überwacht Spiele und rechenintensive Programme (Steam, Blender, OBS, FFmpeg) und aktiviert automatisch den Leistungsmodus. Aktivieren?",
        "Français": "Surveille les jeux et applications lourdes (Steam, Blender, OBS, FFmpeg) et active automatiquement le mode Performance. Activer ?",
        "Español": "Supervisa juegos y programas exigentes (Steam, Blender, OBS, FFmpeg) y activa automáticamente el modo Rendimiento. ¿Activar?",
        "Português": "Monitora jogos e programas pesados (Steam, Blender, OBS, FFmpeg) e ativa automaticamente o modo Desempenho. Ativar?",
        "Italiano": "Monitora giochi e app pesanti (Steam, Blender, OBS, FFmpeg) e attiva automaticamente la modalità Prestazioni. Attivare?",
        "中文": "监控游戏和大型软件（Steam、Blender、OBS、FFmpeg）并自动切换至高性能模式。是否启用？",
        "日本語": "ゲームや高負荷アプリ（Steam、Blender、OBS、FFmpeg）を監視し、自動的にパフォーマンスモードへ切り替えます。有効にしますか？"
    },
    "Stress Test Title": {
        "Русский": "🔥 Тест стабильности и нагрузки ЦП (30 сек)", "Українська": "🔥 Тест стабільності та навантаження ЦП (30 сек)",
        "English": "🔥 CPU Stability & Stress Test (30s)", "Polski": "🔥 Test stabilności i obciążenia CPU (30s)",
        "Deutsch": "🔥 CPU-Stabilitäts- & Stresstest (30s)", "Français": "🔥 Test de stabilité et charge CPU (30s)",
        "Español": "🔥 Prueba de estabilidad y estrés CPU (30s)", "Português": "🔥 Teste de estabilidade e estresse CPU (30s)",
        "Italiano": "🔥 Test di stabilità e stress CPU (30s)", "中文": "🔥 处理器稳定性与压力测试 (30秒)", "日本語": "🔥 CPU安定性・負荷テスト (30秒)"
    },
    "Stress Test Body": {
        "Русский": "Внимание! Все потоки процессора будут нагружены на 100% в течение 30 секунд для проверки охлаждения и стабильности.\n\nВ целях безопасности тест автоматически остановится при достижении 88 °C. Вы берёте на себя ответственность и подтверждаете запуск?",
        "Українська": "Увага! Усі потоки процесора будуть навантажені на 100% протягом 30 секунд для перевірки охолодження та стабільності.\n\nЗадля безпеки тест автоматично зупиниться при досягненні 88 °C. Ви берете на себе відповідальність і підтверджуєте запуск?",
        "English": "Warning! All CPU threads will be loaded to 100% for 30 seconds to test cooling and stability.\n\nFor safety, the test automatically aborts if temperature reaches 88 °C. Do you accept responsibility and start?",
        "Polski": "Uwaga! Wszystkie wątki CPU zostaną obciążone w 100% przez 30 sekund (auto-stop przy 88 °C). Czy akceptujesz odpowiedzialność i uruchamiasz test?",
        "Deutsch": "Achtung! Alle CPU-Threads werden 30 Sekunden lang zu 100% ausgelastet (Auto-Stopp bei 88 °C). Verantwortung übernehmen und starten?",
        "Français": "Attention ! Tous les cœurs CPU seront chargés à 100% pendant 30 secondes (arrêt auto à 88 °C). Accepter la responsabilité et démarrer ?",
        "Español": "¡Atención! Todos los hilos de CPU se cargarán al 100% durante 30 segundos (parada auto a 88 °C). ¿Aceptar responsabilidad e iniciar?",
        "Português": "Atenção! Todos os threads da CPU serão carregados a 100% por 30 segundos (parada auto a 88 °C). Aceitar responsabilidade e iniciar?",
        "Italiano": "Attenzione! Tutti i thread della CPU saranno caricati al 100% per 30 secondi (stop auto a 88 °C). Accettare la responsabilità e avviare?",
        "中文": "警告！所有处理器线程将在 30 秒内满载 100%（达到 88 °C 自动停止）。您是否承担责任并确认启动？",
        "日本語": "警告！30秒間すべてのCPUスレッドに100%の負荷をかけます（88℃到達で自動停止）。自己責任でテストを開始しますか？"
    },
    "Confirm Enable": {
        "Русский": "Подтвердить и включить", "Українська": "Підтвердити та увімкнути",
        "English": "Confirm & Enable", "Polski": "Potwierdź i włącz",
        "Deutsch": "Bestätigen & Aktivieren", "Français": "Confirmer et activer",
        "Español": "Confirmar y activar", "Português": "Confirmar e ativar",
        "Italiano": "Conferma e attiva", "中文": "确认并启用", "日本語": "確認して有効化"
    }
}
TRANSLATIONS.update(EXP_DETAILS_ALL_TR)
for _k, _m in EXP_DETAILS_ALL_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values():
        ANY_TO_EN[_v] = _k

EDIT_RESET_TR = {
    "Edit App Rules List": {
        "Русский": "📝 Список приложений для Авто-турбо", "Українська": "📝 Список програм для Авто-турбо",
        "English": "📝 Edit Auto-Turbo Apps List", "Polski": "📝 Lista aplikacji Auto-Turbo",
        "Deutsch": "📝 Auto-Turbo App-Liste", "Français": "📝 Liste d'apps Auto-Turbo",
        "Español": "📝 Lista de apps Auto-Turbo", "Português": "📝 Lista de apps Auto-Turbo",
        "Italiano": "📝 Elenco app Auto-Turbo", "中文": "📝 编辑自动加速应用列表", "日本語": "📝 自動ターボ対象アプリ一覧"
    },
    "App List Hint": {
        "Русский": "Укажите имена процессов через запятую (например: steam, blender, obs, rpcs3).\nПри запуске любой из этих программ процессор автоматически перейдёт в режим Производительность, а после её закрытия — вернётся в обычный режим.",
        "Українська": "Вкажіть імена процесів через кому (наприклад: steam, blender, obs, rpcs3).\nПід час запуску будь-якої з цих програм процесор автоматично перейде в режим Продуктивність.",
        "English": "Enter process names separated by commas (e.g. steam, blender, obs, rpcs3).\nWhen any of these apps runs, the CPU automatically switches to Performance mode and restores normal mode upon exit.",
    },
    "Save List": {
        "Русский": "Сохранить список", "Українська": "Зберегти список", "English": "Save List"
    },
    "Reset UI Settings": {
        "Русский": "♻️ Сбросить настройки интерфейса", "Українська": "♻️ Скинути налаштування інтерфейсу",
        "English": "♻️ Reset Interface Settings", "Polski": "♻️ Resetuj ustawienia interfejsu",
        "Deutsch": "♻️ Oberfläche zurücksetzen", "Français": "♻️ Réinitialiser l'interface",
        "Español": "♻️ Restablecer interfaz", "Português": "♻️ Redefinir interface",
        "Italiano": "♻️ Ripristina interfaccia", "中文": "♻️ 重置界面设置", "日本語": "♻️ インターフェース設定をリセット"
    },
    "Reset Confirm Body": {
        "Русский": "Будут восстановлены заводские настройки оформления и виджета:\n• Скин: Аврора Pro\n• Верхний виджет: включён (GHz + °C + мини-графики, по центру)\n• Экспериментальные функции: отключены (безопасный режим)\n\nПродолжить сброс?",
        "Українська": "Будуть відновлені заводські налаштування оформлення та віджета:\n• Скін: Аврора Pro\n• Верхній віджет: увімкнено (GHz + °C + міні-графіки, по центру)\n• Експериментальні функції: вимкнено (безпечний режим)\n\nПродовжити скидання?",
        "English": "Default appearance and widget settings will be restored:\n• Skin: Aurora Pro\n• Top Bar Widget: Enabled (GHz + °C + mini-charts, centered)\n• Experimental features: Disabled (safe mode)\n\nProceed with reset?"
    }
}
TRANSLATIONS.update(EDIT_RESET_TR)
for _k, _m in EDIT_RESET_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values():
        ANY_TO_EN[_v] = _k

CONF_ED_TR = {
    "Power Profiles Config": {
        "Русский": "⚙️ Профили питания (Сеть / Батарея)", "Українська": "⚙️ Профілі живлення (Мережа / Батарея)",
        "English": "⚙️ Power Profiles (AC / Battery)", "Polski": "⚙️ Profile zasilania (Sieć / Bateria)",
        "Deutsch": "⚙️ Energieprofile (Netzteil / Akku)", "Français": "⚙️ Profils d'alimentation (Secteur / Batterie)",
        "Español": "⚙️ Perfiles de energía (CA / Batería)", "Português": "⚙️ Perfis de energia (CA / Bateria)",
        "Italiano": "⚙️ Profili energetici (Rete / Batteria)", "中文": "⚙️ 电源配置文件 (交流电/电池)", "日本語": "⚙️ 電源プロファイル (AC / バッテリー)"
    },
    "Charger Section": {
        "Русский": "🔌 От сети (AC Charger)", "Українська": "🔌 Від мережі (AC Charger)",
        "English": "🔌 AC Power (Charger)", "Polski": "🔌 Zasilanie sieciowe (AC)",
        "Deutsch": "🔌 Netzbetrieb (AC)", "Français": "🔌 Secteur (AC)",
        "Español": "🔌 Corriente alterna (AC)", "Português": "🔌 Alimentação AC",
        "Italiano": "🔌 Alimentazione rete (AC)", "中文": "🔌 交流电源 (AC)", "日本語": "🔌 AC電源"
    },
    "Battery Section": {
        "Русский": "🔋 От батареи (Battery)", "Українська": "🔋 Від батареї (Battery)",
        "English": "🔋 Battery Power", "Polski": "🔋 Zasilanie bateryjne",
        "Deutsch": "🔋 Akkubetrieb", "Français": "🔋 Batterie",
        "Español": "🔋 Batería", "Português": "🔋 Bateria",
        "Italiano": "🔋 Batteria", "中文": "🔋 电池供电", "日本語": "🔋 バッテリー駆動"
    },
    "Governor Label": {
        "Русский": "Режим процессора (Governor):", "Українська": "Режим процесора (Governor):",
        "English": "CPU Governor:", "Polski": "Zarządca CPU (Governor):",
        "Deutsch": "CPU-Governor:", "Français": "Gouverneur CPU :",
        "Español": "Gobernador CPU:", "Português": "Governador CPU:",
        "Italiano": "Governor CPU:", "中文": "处理器调度器：", "日本語": "CPUガバナー："
    },
    "Turbo Label": {
        "Русский": "Режим Turbo Boost:", "Українська": "Режим Turbo Boost:",
        "English": "Turbo Boost Policy:", "Polski": "Tryb Turbo Boost:",
        "Deutsch": "Turbo-Boost-Modus:", "Français": "Mode Turbo Boost :",
        "Español": "Modo Turbo Boost:", "Português": "Modo Turbo Boost:",
        "Italiano": "Modalità Turbo Boost:", "中文": "睿频加速策略：", "日本語": "ターボブースト設定："
    },
    "Save & Apply": {
        "Русский": "Сохранить и применить", "Українська": "Зберегти та застосувати",
        "English": "Save & Apply", "Polski": "Zapisz i zastosuj",
        "Deutsch": "Speichern & Anwenden", "Français": "Enregistrer et appliquer",
        "Español": "Guardar y aplicar", "Português": "Salvar e aplicar",
        "Italiano": "Salva e applica", "中文": "保存并应用", "日本語": "保存して適用"
    }
}
TRANSLATIONS.update(CONF_ED_TR)
for _k, _m in CONF_ED_TR.items():
    ANY_TO_EN[_k] = _k
    for _v in _m.values():
        ANY_TO_EN[_v] = _k

CONF_CLEAN_TR = {
    "Charger Section": {
        "Русский": "🔌 От сети (AC)", "Українська": "🔌 Від мережі (AC)",
        "English": "🔌 AC Power", "Polski": "🔌 Zasilanie sieciowe (AC)",
        "Deutsch": "🔌 Netzbetrieb (AC)", "Français": "🔌 Secteur (AC)",
        "Español": "🔌 Corriente alterna (AC)", "Português": "🔌 Alimentação AC",
        "Italiano": "🔌 Alimentazione rete (AC)", "中文": "🔌 交流电源 (AC)", "日本語": "🔌 AC電源"
    },
    "Battery Section": {
        "Русский": "🔋 От батареи", "Українська": "🔋 Від батареї",
        "English": "🔋 Battery Power", "Polski": "🔋 Zasilanie bateryjne",
        "Deutsch": "🔋 Akkubetrieb", "Français": "🔋 Batterie",
        "Español": "🔋 Batería", "Português": "🔋 Bateria",
        "Italiano": "🔋 Batteria", "中文": "🔋 电池供电", "日本語": "🔋 バッテリー駆動"
    }
}
TRANSLATIONS.update(CONF_CLEAN_TR)
for _k, _m in CONF_CLEAN_TR.items():
    for _v in _m.values():
        ANY_TO_EN[_v] = _k

EXP_ICONS_TR = {
    "CPU Frequency Control": {
        "Русский": "⚡ Управление частотой процессора", "Українська": "⚡ Керування частотою процесора",
        "English": "⚡ CPU Frequency Control", "Polski": "⚡ Sterowanie częstotliwością CPU",
        "Deutsch": "⚡ CPU-Frequenzsteuerung", "Français": "⚡ Contrôle de fréquence CPU",
        "Español": "⚡ Control de frecuencia CPU", "Português": "⚡ Controle de frequência CPU",
        "Italiano": "⚡ Controllo frequenza CPU", "中文": "⚡ 处理器频率控制", "日本語": "⚡ CPU周波数制御"
    },
    "App Rules Auto-Turbo": {
        "Русский": "🎮 Авто-турбо для игр и рендера", "Українська": "🎮 Авто-турбо для ігор та рендеру",
        "English": "🎮 Auto-Turbo for Games & Render", "Polski": "🎮 Auto-Turbo dla gier i renderu",
        "Deutsch": "🎮 Auto-Turbo für Spiele & Render", "Français": "🎮 Auto-Turbo jeux et rendu",
        "Español": "🎮 Auto-Turbo juegos y render", "Português": "🎮 Auto-Turbo jogos e render",
        "Italiano": "🎮 Auto-Turbo giochi e render", "中文": "🎮 游戏与渲染自动加速", "日本語": "🎮 ゲーム・描画自動ターボ"
    }
}
TRANSLATIONS.update(EXP_ICONS_TR)
for _k, _m in EXP_ICONS_TR.items():
    for _v in _m.values():
        ANY_TO_EN[_v] = _k

STRESS_NAME_TR = {
    "CPU Stress Test (30s)": {
        "Русский": "🔥 Тест нагрузки ЦП (Стресс-тест)", "Українська": "🔥 Тест навантаження ЦП (Стрес-тест)",
        "English": "🔥 CPU Stress Test", "Polski": "🔥 Test obciążenia CPU (Stress Test)",
        "Deutsch": "🔥 CPU-Stresstest", "Français": "🔥 Test de charge CPU (Stress Test)",
        "Español": "🔥 Prueba de estrés CPU", "Português": "🔥 Teste de estresse CPU",
        "Italiano": "🔥 Stress test CPU", "中文": "🔥 处理器压力测试", "日本語": "🔥 CPU負荷テスト (ストレステスト)"
    }
}
TRANSLATIONS.update(STRESS_NAME_TR)
for _k, _m in STRESS_NAME_TR.items():
    for _v in _m.values():
        ANY_TO_EN[_v] = _k
