import sys
import types
import enum
import importlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "freebox_plus"

def _module(name, **attrs):
    module = types.ModuleType(name)
    for k, v in attrs.items():
        setattr(module, k, v)
    sys.modules[name] = module
    if "." in name:
        parent, child = name.rsplit(".", 1)
        setattr(sys.modules[parent], child, module)
    return module

class Anything:
    def __getattr__(self, name):
        return name

class CoordinatorEntity:
    def __init__(self, coordinator):
        self.coordinator = coordinator

    @property
    def available(self):
        return True

class DataUpdateCoordinator:
    def __class_getitem__(cls, item):
        return cls

    def __init__(self, *args, **kwargs):
        pass

class UpdateFailed(Exception):
    pass

class HomeAssistantError(Exception):
    pass

class ConfigEntryAuthFailed(Exception):
    pass

class Unauthorized(Exception):
    def __init__(self, *args, **kwargs):
        pass

class AbortFlow(Exception):
    pass

class ConfigFlow:
    def __init_subclass__(cls, **kwargs):
        pass

    source = "user"
    hass = None

    async def async_set_unique_id(self, uid):
        self.uid = uid

    def _abort_if_unique_id_configured(self):
        pass

    def _abort_if_unique_id_mismatch(self, reason):
        if getattr(self, "uid", None) != "box1":
            raise AbortFlow(reason)

    def async_show_form(self, step_id, **kw):
        return ("form", step_id, kw.get("errors"))

    def async_create_entry(self, **kw):
        return ("create", kw["data"])

    def async_abort(self, reason):
        return ("abort", reason)

    def _get_reauth_entry(self):
        return "entry"

    def async_update_reload_and_abort(self, entry, data_updates):
        return ("reauth", entry, data_updates)

CoverFeature = enum.IntFlag("CoverFeature", "OPEN CLOSE STOP")
PlayerFeature = enum.IntFlag("PlayerFeature", "VOLUME_SET VOLUME_MUTE PLAY PAUSE STOP NEXT_TRACK PREVIOUS_TRACK")

def _first(*args, **kwargs):
    return args[0] if args else None

def install():
    if "fbx" in sys.modules:
        return

    if "aiohttp" not in sys.modules:
        _module(
            "aiohttp",
            ClientTimeout=lambda **kw: None,
            ClientError=type("ClientError", (Exception,), {}),
            ClientSession=object,
        )

    _module(
        "voluptuous",
        Schema=_first,
        Required=_first,
        Optional=_first,
        In=_first,
        Any=_first,
        All=_first,
        Coerce=_first,
        Range=_first,
    )

    _module("homeassistant")
    _module("homeassistant.components")
    _module("homeassistant.helpers")

    _module(
        "homeassistant.components.button",
        ButtonEntity=type("ButtonEntity", (), {}),
    )
    _module(
        "homeassistant.components.number",
        NumberEntity=type("NumberEntity", (), {}),
    )
    _module(
        "homeassistant.components.switch",
        SwitchEntity=type("SwitchEntity", (), {}),
    )
    _module(
        "homeassistant.components.select",
        SelectEntity=type("SelectEntity", (), {}),
    )
    _module(
        "homeassistant.components.sensor",
        SensorEntity=type("SensorEntity", (), {}),
        SensorDeviceClass=Anything(),
        SensorStateClass=Anything(),
    )
    _module(
        "homeassistant.components.cover",
        CoverEntity=type("CoverEntity", (), {}),
        CoverEntityFeature=CoverFeature,
        CoverDeviceClass=Anything(),
    )
    _module(
        "homeassistant.components.media_player",
        MediaPlayerEntity=type("MediaPlayerEntity", (), {}),
        MediaPlayerEntityFeature=PlayerFeature,
        MediaPlayerState=Anything(),
    )
    _module(
        "homeassistant.components.binary_sensor",
        BinarySensorEntity=type("BinarySensorEntity", (), {}),
        BinarySensorDeviceClass=Anything(),
    )
    _module("homeassistant.helpers.entity_registry")
    _module(
        "homeassistant.config_entries",
        ConfigEntry=object,
        ConfigFlow=ConfigFlow,
        OptionsFlow=type("OptionsFlow", (), {}),
        SOURCE_REAUTH="reauth",
    )
    _module(
        "homeassistant.const",
        CONF_HOST="host",
        Platform=Anything(),
        SIGNAL_STRENGTH_DECIBELS_MILLIWATT="dBm",
    )
    _module(
        "homeassistant.core",
        HomeAssistant=object,
        ServiceCall=object,
        ServiceResponse=object,
        SupportsResponse=Anything(),
        callback=lambda f: f,
    )
    _module(
        "homeassistant.exceptions",
        HomeAssistantError=HomeAssistantError,
        Unauthorized=Unauthorized,
        ConfigEntryAuthFailed=ConfigEntryAuthFailed,
    )
    _module(
        "homeassistant.helpers.config_validation",
        config_entry_only_config_schema=_first,
        string=str,
        boolean=bool,
    )
    _module(
        "homeassistant.helpers.device_registry",
        DeviceInfo=dict,
    )
    _module(
        "homeassistant.helpers.entity_platform",
        AddEntitiesCallback=object,
    )
    _module(
        "homeassistant.helpers.aiohttp_client",
        async_get_clientsession=lambda hass: None,
    )
    _module(
        "homeassistant.helpers.event",
        async_track_time_interval=lambda hass, action, interval: (lambda: None),
    )
    def _register_admin(hass, domain, service, func, schema=None, **kw):
        async def wrapper(call):
            if call.context.user_id:
                user = await hass.auth.async_get_user(call.context.user_id)
                if user is None or not user.is_admin:
                    raise Unauthorized()
            return await func(call)

        hass.services.async_register(domain, service, wrapper, schema=schema, **kw)

    _module(
        "homeassistant.helpers.service",
        async_register_admin_service=_register_admin,
    )
    _module(
        "homeassistant.helpers.typing",
        ConfigType=object,
    )
    _module(
        "homeassistant.helpers.update_coordinator",
        CoordinatorEntity=CoordinatorEntity,
        DataUpdateCoordinator=DataUpdateCoordinator,
        UpdateFailed=UpdateFailed,
    )

    package = _module("fbx")
    package.__path__ = [str(ROOT)]


def load(name: str):
    install()
    return importlib.import_module(f"fbx.{name}")


def load_init():
    install()
    module = _module("fbx_init", __package__="fbx")
    code = (ROOT / "__init__.py").read_text(encoding="utf-8")
    exec(compile(code, "__init__.py", "exec"), module.__dict__)
    return module

class FakeEntry:
    unique_id = "u"

    def __init__(self, coordinator, options=None):
        self.runtime_data = coordinator
        self.options = options or {}

    def async_on_unload(self, func):
        pass

class FakeCoordinator:
    def __init__(self, data, client=None):
        self.data = data
        self.client = client
        self.listeners = []

    def async_add_listener(self, func):
        self.listeners.append(func)

    async def async_request_refresh(self):
        pass

class FakeClient:
    def __init__(self, answers=None):
        self.answers = answers or {}
        self.sent = []

    async def call(self, method, path, body=None):
        if method != "GET":
            self.sent.append((method, path, body))
            return self.answers.get(("PUT_RESULT", path))
        value = self.answers.get(path)
        if isinstance(value, Exception):
            raise value
        return value
