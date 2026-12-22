import time
from statistics import mean


class Snapshot:
    def __init__(
        self,
        Server: 'Server',
        rounding: int = 2,
        duration: float = 0.0,
        interval: float = 0.5,
        drop_outliers: int = 0,
        gb: bool = False,
    ):
        '''
        Takes a snapshot of server resources.
        If duration > 0, performs smoothing by sampling repeatedly.

        duration: total seconds to sample (0 = no smoothing)
        interval: delay between samples
        drop_outliers: number of highest and lowest samples to drop (per metric);
            ignored for a metric with too few samples to drop that many

        Metrics the server cannot provide are None.
        '''
        self.Server = Server

        # --- sampling mode ---
        if duration > 0:
            samples = {
                'ram': [],
                'cpu': [],
                'network_in': [],
                'network_out': [],
                'tps': [],
            }

            end = time.monotonic() + duration
            while time.monotonic() < end:
                samples['ram'].append(Server.getRAM(rounding, gb))
                samples['cpu'].append(Server.getCPU())
                samples['network_in'].append(Server.getNetworkIn(rounding, gb))
                samples['network_out'].append(Server.getNetworkOut(rounding, gb))
                if hasattr(Server, 'getTPS'):
                    samples['tps'].append(Server.getTPS())
                time.sleep(interval)

            def smooth(values):
                # an offline server reports None
                values = sorted(value for value in values if value is not None)
                if not values:
                    return None
                if 0 < drop_outliers * 2 < len(values):
                    values = values[drop_outliers:len(values) - drop_outliers]
                return round(mean(values), rounding)

            self.ram = smooth(samples['ram'])
            self.cpu = smooth(samples['cpu'])
            self.network_in = smooth(samples['network_in'])
            self.network_out = smooth(samples['network_out'])
            self.tps = smooth(samples['tps'])

        # --- instant snapshot (no smoothing) ---
        else:
            self.ram = Server.getRAM(rounding, gb)
            self.cpu = Server.getCPU()
            self.network_in = Server.getNetworkIn(rounding, gb)
            self.network_out = Server.getNetworkOut(rounding, gb)
            self.tps = Server.getTPS() if hasattr(Server, 'getTPS') else None

        # these are not smoothed
        self.players = Server.getPlayers('count') if hasattr(Server, 'getPlayers') else None
        self.uptime = Server.getUptime()
        self.uptime_formatted = Server.getUptime(True)

    def __str__(self):
        base = (
            f'Server: {self.Server.name}\n'
            f'Uptime: {self.uptime_formatted}\n'
            f'RAM: {self.ram}\n'
            f'CPU: {self.cpu}\n'
            f'Network (in): {self.network_in}\n'
            f'Network (out): {self.network_out}'
        )
        if self.tps is not None:
            base += f'\nTPS: {self.tps}'
        if self.players is not None:
            base += f'\nOnline players: {self.players}'
        return base
