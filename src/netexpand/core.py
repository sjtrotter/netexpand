import ipaddress
import random


class RandomizeLimitError(ValueError):
    """The requested shuffle exceeds the in-memory item limit."""


def expand_network(network_str):
    """
    Takes a network string (CIDR, dashed, or splat) and yields (IPv4Network, is_range) pairs.
    is_range is True for dashed and splat input, where every address in the block is a host.
    """
    # 1. SPLAT NOTATION (e.g., 192.168.1.* or 10.0.*.*)
    if '*' in network_str:
        start_str = network_str.replace('*', '0')
        end_str = network_str.replace('*', '255')
        
        start_ip = ipaddress.IPv4Address(start_str)
        end_ip = ipaddress.IPv4Address(end_str)
        
        yield from _range_blocks(start_ip, end_ip)
        return

    # 2. DASH NOTATION (e.g., 192.168.1.10-50 or 10.0.0.0-10.0.255.255)
    if '-' in network_str:
        pre_dash, post_dash = network_str.split('-', 1)
        
        start_ip = ipaddress.IPv4Address(pre_dash)
        
        # Check if post_dash is a full IP or just the final octet
        if '.' in post_dash:
            end_ip = ipaddress.IPv4Address(post_dash)
        else:
            parts = pre_dash.split('.')
            base_prefix = '.'.join(parts[:-1]) + '.' if len(parts) > 1 else ''
            end_ip = ipaddress.IPv4Address(f"{base_prefix}{post_dash}")
        
        yield from _range_blocks(start_ip, end_ip)
        return

    # 3. CIDR NOTATION (e.g., 192.168.1.0/24)
    # If no CIDR is provided, strict=False assumes it's a /32 host.
    yield ipaddress.IPv4Network(network_str, strict=False), False

def _range_blocks(start_ip, end_ip):
    for net in ipaddress.summarize_address_range(start_ip, end_ip):
        yield net, True

def _hosts(net, is_range):
    return iter(net) if is_range else net.hosts()

def _host_count(net, is_range):
    if is_range or net.prefixlen in (31, 32):
        return net.num_addresses
    return net.num_addresses - 2

def get_components(networks, component_type, randomize=False):
    """
    Yields the requested components (hosts, networks, etc.) from an iterable of
    (IPv4Network, is_range) pairs as produced by expand_network.
    """
    # Collapse overlapping networks to deduplicate without using a memory-heavy set()
    # Ranges and CIDRs collapse separately because their host rules differ.
    ranges, cidrs = [], []
    for net, is_range in networks:
        (ranges if is_range else cidrs).append(net)
    collapsed_nets = [(net, True) for net in ipaddress.collapse_addresses(ranges)]
    collapsed_nets += [(net, False) for net in ipaddress.collapse_addresses(cidrs)]

    if randomize:
        # Calculate total memory footprint before executing
        total_items = 0
        for net, is_range in collapsed_nets:
            if component_type == 'hosts':
                total_items += _host_count(net, is_range)
            else:
                total_items += 1

        # Hard limit: 65,536 (a /16 network) to prevent OOM
        if total_items > 65536:
            raise RandomizeLimitError(
                f"Cannot randomize {total_items} items in memory. "
                "Maximum allowed for -r is 65536 (a /16 network). Remove -r to stream output."
            )

        # If safe, load into memory, shuffle, and yield
        results = []
        for net, is_range in collapsed_nets:
            if component_type == 'hosts':
                results.extend(str(host) for host in _hosts(net, is_range))
            elif component_type == 'networks':
                results.append(str(net))
            elif component_type == 'broadcast':
                results.append(str(net.broadcast_address))
                
        random.shuffle(results)
        yield from results
        return

    # STANDARD STREAMING MODE (Zero Memory Footprint)
    for net, is_range in collapsed_nets:
        if component_type == 'hosts':
            for host in _hosts(net, is_range):
                yield str(host)
        elif component_type == 'networks':
            yield str(net)
        elif component_type == 'broadcast':
            yield str(net.broadcast_address)