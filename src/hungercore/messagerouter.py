import logging
from datetime import datetime
from pathlib import Path

from mapres import MapResolver, maps

from .utils.buffer import Buffer


class MessageRouter:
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

        self.buffer = Buffer(enabled=buffer_enabled)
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
        level = name.lower()
        self.custom_levels[level] = {
            'prefix': prefix,
            'file_method': file_method,
            'routes': routes or ['origin', 'filelog'],
        }

        def level_method(text: str, **ctx) -> None:
            self._route(level, text, None, None, ctx)

        setattr(self, level, level_method)

    def _init_file_logger(self) -> None:
        date = datetime.now().strftime('%Y-%m-%d')
        log_file = self.log_path / f'{self.name}_{date}.log'
        if self.logger.handlers:
            return

        handler = logging.FileHandler(str(log_file))
        handler.setFormatter(logging.Formatter(
            '[%(asctime)s] [%(levelname)s] %(message)s',
            datefmt='%H:%M:%S',
        ))
        self.logger.addHandler(handler)

    def _format(self, text: str, maps: list, **ctx) -> str:
        return self.res(text, override_maps=maps, **ctx)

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
        selected_maps = override_maps or route_maps
        all_maps = self._merge_maps(self.common_maps, selected_maps)
        all_maps = self._merge_maps(all_maps, extra_maps)
        return self._format(text, all_maps, **ctx)

    def _resolve_prefix(self, level: str, ctx: dict) -> str:
        if level is None:
            return ''

        normalized = level.lower()
        if normalized == 'custom':
            return ctx.get('prefix', '')

        if normalized in {'info', 'warn', 'error'}:
            prefix = getattr(self, f'{normalized}_prefix')
        elif normalized in self.custom_levels:
            prefix = self.custom_levels[normalized]['prefix']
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
        normalized = level.lower()
        if normalized in self.custom_levels:
            method = self.custom_levels[normalized]['file_method']
            if method:
                getattr(self.logger, method)(message)
            return

        log_method = {
            'info': self.logger.info,
            'warn': self.logger.warning,
            'error': self.logger.error,
        }[normalized]
        log_method(message)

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
            self.buffer.captured.append(message)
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
            server.bridge.log(message, level=level.upper())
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
