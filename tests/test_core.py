import pytest

from netexpand.core import RandomizeLimitError, expand_network, get_components


def hosts(*network_strs, randomize=False):
    networks = (net for s in network_strs for net in expand_network(s))
    return list(get_components(networks, 'hosts', randomize))


def test_dashed_range_includes_block_boundaries():
    assert hosts('192.168.1.10-15') == [f'192.168.1.{i}' for i in range(10, 16)]


def test_dashed_range_full_octet():
    assert len(hosts('10.0.0.1-254')) == 254


def test_dashed_range_full_ip():
    assert len(hosts('10.0.0.0-10.0.1.255')) == 512


def test_splat_includes_every_address():
    result = hosts('192.168.1.*')
    assert len(result) == 256
    assert result[0] == '192.168.1.0'
    assert result[-1] == '192.168.1.255'


def test_cidr_excludes_network_and_broadcast():
    assert hosts('192.168.1.0/30') == ['192.168.1.1', '192.168.1.2']


def test_overlapping_ranges_deduplicate():
    assert hosts('10.0.0.1-5', '10.0.0.4-8') == [f'10.0.0.{i}' for i in range(1, 9)]


def test_randomized_range_has_every_address():
    assert sorted(hosts('192.168.1.10-15', randomize=True)) == hosts('192.168.1.10-15')


def test_randomize_limit_counts_range_addresses():
    assert len(hosts('10.0.*.*', randomize=True)) == 65536
    with pytest.raises(RandomizeLimitError):
        hosts('10.0.0.0-10.1.0.0', randomize=True)


def test_broadcast_component_for_splat():
    networks = expand_network('10.0.0.*')
    assert list(get_components(networks, 'broadcast')) == ['10.0.0.255']
