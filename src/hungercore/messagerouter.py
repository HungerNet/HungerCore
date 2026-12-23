import logging
import os
import unicodedata
from datetime import datetime
from pathlib import Path

from mapres import MapResolver, datamap, maps
from mapres.exceptions import MapResError

from .utils.buffer import Buffer
from .utils.exceptions import InvalidLevelError


@datamap(missing_key='raw')
class _KeepUnknownTokens:
    '''Empty map that makes mapres leave unknown tokens as they are instead of raising.'''


def _clean(value):
    '''Make control characters in a value visible, so it cannot drive the terminal.'''
    if isinstance(value, BaseException):
        value = str(value)
    if isinstance(value, str):
        return ''.join(
            ch.encode('unicode_escape').decode()
            if unicodedata.category(ch) == 'Cc' and ch not in '\n\t'
            else ch
            for ch in value
        )
    if type(value) is dict:
        return {key: _clean(item) for key, item in value.items()}
    if type(value) in (list, tuple):
        return type(value)(_clean(item) for item in value)
    return value


class _DailyFileHandler(logging.FileHandler):
    '''Writes to ``<name>_<date>.log`` and moves to a new file when the date changes.'''

    def __init__(self, directory: Path, name: str) -> None:
        self.directory = directory
        self.log_name = name
        super().__init__(self._current_path(), encoding='utf-8')

    def _current_path(self) -> str:
        date = datetime.now().strftime('%Y-%m-%d')
        return os.path.abspath(self.directory / f'{self.log_name}_{date}.log')

    def emit(self, record: logging.LogRecord) -> None:
        try:
            path = self._current_path()
            if path != self.baseFilename:
                if self.stream:
                    self.stream.close()
                    self.stream = None
                self.baseFilename = path
            super().emit(record)
        except Exception:
            self.handleError(record)


class MessageRouter:
    '''
    Routes messages to the console, log files and servers.

    Message text is a template. Pass untrusted values (player names, chat) as
    context, ``router.info('{{player}} joined', player=name)``, rather than
    formatting them into the text, so tokens inside them are never resolved and
    control characters (terminal escape codes) are shown instead of sent.
    '''

    _FILE_METHODS = {
        'debug': 'debug',
        'info': 'info',
        'warn': 'warning',
        'warning': 'warning',
        'error': 'error',
        'critical': 'critical',
        'fatal': 'critical',
    }

    def __init__(
        self,
        name: str,
        Servers: list,
        log_path: str,
        origin_maps: list = None,
        destination_maps: list = None,
        broadcast_maps: list = None,
        file_maps: list = None,
        prefix_maps: list = None,
        file_prefix: str = None,
        info_prefix: str = '<white>[%hh%:%mm%:%ss%] [INFO]: ',
        warn_prefix: str = '<yellow>[%hh%:%mm%:%ss%] [WARN]: ',
        error_prefix: str = '<red>[%hh%:%mm%:%ss%] [ERROR]: ',
        buffer_enabled: bool = False,
        origin_output: bool = True,
        common_maps: list = None,
        buffer_limit: int = 1000,
    ) -> None:
        self.name = name
        self.Servers = Servers

        self.common_maps = list(common_maps or [])
        self.origin_maps = origin_maps if origin_maps is not None else [maps.ascii_colors]
        self.destination_maps = destination_maps if destination_maps is not None else [maps.ascii_colors]
        self.broadcast_maps = broadcast_maps if broadcast_maps is not None else [maps.mc_colors]
        self.file_maps = file_maps if file_maps is not None else [maps.strip_colors]
        self.prefix_maps = prefix_maps if prefix_maps is not None else [maps.ascii_colors, maps.time]
        self.file_prefix = file_prefix

        self.info_prefix = info_prefix
        self.warn_prefix = warn_prefix
        self.error_prefix = error_prefix

        self.resolver = MapResolver()
        self.res = self.resolver.res

        self.log_path = Path(log_path)
        self.log_path.mkdir(parents=True, exist_ok=True)
        self.logger = logging.getLogger(name)
        self.logger.setLevel(logging.DEBUG)
        self._init_file_logger()

        self.custom_levels: dict = {}
        self.ROUTES = {
            'origin': self.origin,
            'destination': self.destination,
            'broadcast': self.broadcast,
            'filelog': self.filelog,
        }

        self.buffer = Buffer(enabled=buffer_enabled, limit=buffer_limit)
        self.origin_output = origin_output

    def enableOriginOutput(self) -> None:
        self.origin_output = True

    def disableOriginOutput(self) -> None:
        self.origin_output = False

    def registerLevel(
        self,
        name: str,
        prefix: str,
        file_method: str = None,
        routes: list = None,
    ) -> None:
        '''
        Add a level, callable as ``router.<name>(text)``.

        file_method: logger method for the log file (default: the one matching
            the level's name, otherwise ``info``)
        routes: where messages go (default: origin and filelog); leave out
            ``filelog`` to keep a level out of the log file
        '''
        level = name.lower()
        replaceable = level in self.custom_levels or level in {'info', 'warn', 'error'}
        if not replaceable and hasattr(self, level):
            raise InvalidLevelError(f"'{name}' is reserved by MessageRouter and cannot be used as a level name.")

        self.custom_levels[level] = {
            'prefix': prefix,
            'file_method': file_method,
            'routes': routes or ['origin', 'filelog'],
        }

        def level_method(
            text: str,
            extra_maps: list = None,
            override_maps: list = None,
            **ctx,
        ) -> None:
            self._route(level, text, extra_maps, override_maps, ctx)

        setattr(self, level, level_method)

    def _init_file_logger(self) -> None:
        # Loggers are shared by name, so only skip when this exact log is already attached.
        directory = self.log_path.resolve()
        for existing in self.logger.handlers:
            if isinstance(existing, _DailyFileHandler) and existing.directory == directory:
                return

        handler = _DailyFileHandler(directory, self.name)
        handler.setFormatter(logging.Formatter(
            '[%(asctime)s] [%(levelname)s] %(message)s',
            datefmt='%H:%M:%S',
        ))
        self.logger.addHandler(handler)

    def _format(self, text: str, maps: list, **ctx) -> str:
        '''
        Resolve tokens in text. Logging must not fail because of what a message
        contains (``12:30:45`` and ``<Steve>`` both look like tokens), so unknown
        tokens are kept, and text that cannot be resolved is returned unchanged.
        '''
        mode = next(
            (m.__missing_key__ for m in maps if getattr(m, '__missing_key__', None) is not None),
            'error',
        )
        if mode == 'error':
            guard = _KeepUnknownTokens()
            if maps:
                # Match the first map so the guard adds no syntax of its own.
                guard.__syntax__ = getattr(maps[0], '__syntax__', None)
            maps = [guard, *maps]

        ctx = {key: _clean(value) for key, value in ctx.items()}
        try:
            return self.res(text, override_maps=maps, **ctx)
        except MapResError:
            return text

    @staticmethod
    def _merge_maps(base: list, extra: list = None) -> list:
        return [*base, *(extra or [])]

    def _format_route(
        self,
        text: str,
        route_maps: list,
        extra_maps: list,
        override_maps: list,
        ctx: dict,
    ) -> str:
        selected_maps = route_maps if override_maps is None else override_maps
        all_maps = self._merge_maps(self.common_maps, selected_maps)
        all_maps = self._merge_maps(all_maps, extra_maps)
        return self._format(text, all_maps, **ctx)

    def _resolve_prefix(self, level: str, ctx: dict) -> str:
        if level is None:
            return ''

        normalized = level.lower()
        if normalized in self.custom_levels:
            prefix = self.custom_levels[normalized]['prefix']
        elif normalized == 'custom':
            return ctx.get('prefix', '')
        elif normalized in {'info', 'warn', 'error'}:
            prefix = getattr(self, f'{normalized}_prefix')
        else:
            prefix = level

        prefix_maps = self._merge_maps(self.common_maps, self.prefix_maps)
        return self._format(prefix, prefix_maps, **ctx)

    def _route(
        self,
        level: str,
        text: str,
        extra_maps: list,
        override_maps: list,
        ctx: dict,
    ) -> None:
        config = self.custom_levels.get(level.lower())
        routes = config['routes'] if config else ['origin', 'filelog']
        for route in routes:
            self.ROUTES[route](
                text,
                level=level,
                extra_maps=extra_maps,
                override_maps=override_maps,
                **ctx,
            )

    def _log_file(self, level: str, message: str) -> None:
        # Indent continuation lines so a message cannot forge separate log entries.
        message = message.replace('\r\n', '\n').replace('\r', '\n').replace('\n', '\n    ')

        normalized = (level or 'info').lower()
        config = self.custom_levels.get(normalized)
        if config and config['file_method']:
            method = config['file_method']
        else:
            method = normalized if normalized in self._FILE_METHODS else 'info'

        getattr(self.logger, self._FILE_METHODS.get(method, method))(message)

    def origin(
        self,
        text: str,
        level: str = 'info',
        extra_maps: list = None,
        override_maps: list = None,
        **ctx,
    ) -> str:
        message = self._format_route(text, self.origin_maps, extra_maps, override_maps, ctx)
        message = self._resolve_prefix(level, ctx) + message
        if self.buffer.enabled:
            self.buffer.append(message)
        if self.origin_output:
            print(message)
        return message

    def destination(
        self,
        text: str,
        level: str = 'info',
        extra_maps: list = None,
        override_maps: list = None,
        **ctx,
    ) -> str:
        message = self._format_route(text, self.destination_maps, extra_maps, override_maps, ctx)
        for server in self.Servers:
            server.bridge.log(message, level=(level or 'info').upper())
        return message

    def broadcast(
        self,
        text: str,
        prefix: str = None,
        extra_maps: list = None,
        override_maps: list = None,
        level: str = 'info',
        **ctx,
    ) -> str:
        if prefix is None:
            prefix = f'[{self.name}] '

        message = self._format_route(text, self.broadcast_maps, extra_maps, override_maps, ctx)
        for server in self.Servers:
            server.bridge.broadcast(message, prefix)
        return message

    def filelog(
        self,
        text: str,
        level: str = 'info',
        extra_maps: list = None,
        override_maps: list = None,
        **ctx,
    ) -> str:
        message = self._format_route(text, self.file_maps, extra_maps, override_maps, ctx)
        if self.file_prefix:
            file_prefix = self._format_route(
                self.file_prefix,
                self.file_maps,
                extra_maps,
                override_maps,
                ctx,
            )
            message = file_prefix + message
        self._log_file(level, message)
        return message

    def info(
        self,
        text: str,
        extra_maps: list = None,
        override_maps: list = None,
        **ctx,
    ) -> None:
        self._route('info', text, extra_maps, override_maps, ctx)

    def warn(
        self,
        text: str,
        extra_maps: list = None,
        override_maps: list = None,
        **ctx,
    ) -> None:
        self._route('warn', text, extra_maps, override_maps, ctx)

    def error(
        self,
        text: str,
        extra_maps: list = None,
        override_maps: list = None,
        **ctx,
    ) -> None:
        self._route('error', text, extra_maps, override_maps, ctx)
