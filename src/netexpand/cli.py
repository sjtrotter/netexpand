import argparse
import errno
import os
import stat
import sys
from .core import RandomizeLimitError, expand_network, get_components

try:
    from ._version import version as __version__
except ImportError:
    __version__ = "unknown (not installed via pip/git)"

def parse_args(args):
    parser = argparse.ArgumentParser(
        description="Expands networks given in CIDR, dashed, or splat format."
    )
    
    parser.add_argument('network', nargs='+', help="Network(s) to expand")
    parser.add_argument('-r', '--random', action='store_true', help="Randomize output IPs")
    parser.add_argument(
        '-t', '--type', 
        choices=['hosts', 'networks', 'broadcast'], 
        default='hosts',
        help="Specify what component of the network to output (default: hosts)"
    )
    parser.add_argument('-V', '--version', action='version', version=f"%(prog)s version {__version__}")

    return parser.parse_args(args)

def main(args=None):
    try:
        _run(args)
        # Small writes may not reach the pipe until the final flush.
        sys.stdout.flush()
    except KeyboardInterrupt:
        sys.exit(130)
    except RandomizeLimitError as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)
    except OSError as e:
        # Windows can report EINVAL when the reader closes a pipe.
        if not isinstance(e, BrokenPipeError) and not (
            os.name == 'nt' and e.errno == errno.EINVAL
            and stat.S_ISFIFO(os.fstat(sys.stdout.fileno()).st_mode)
        ):
            raise
        # Prevent a second failed flush during interpreter shutdown.
        with open(os.devnull, 'w') as devnull:
            os.dup2(devnull.fileno(), sys.stdout.fileno())
        sys.exit(1)


def _run(args):
    parsed = parse_args(args)
    
    # Generator expression to lazily evaluate inputted networks
    def generate_networks():
        for net_str in parsed.network:
            try:
                yield from expand_network(net_str)
            except ValueError as e:
                print(f"invalid network: {net_str} ({e})", file=sys.stderr)
                sys.exit(1)

    for out in get_components(generate_networks(), parsed.type, parsed.random):
        print(out)

if __name__ == "__main__":
    main()