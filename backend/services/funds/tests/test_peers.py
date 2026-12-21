from funds_service.funds_api import peer_stats


def _row(i, ret=None, flow=None, nav=None, ter=None):
    return {"id": i, "return_total_pct": ret, "flow_mln": flow, "nav_mln": nav, "ter_pct": ter}


def test_ranks_count_only_peers_with_data():
    rows = [
        _row(1, ret=10.0, flow=5.0, nav=1000.0, ter=1.5),
        _row(2, ret=12.0, flow=None, nav=2000.0, ter=1.0),
        _row(3, ret=None, flow=None, nav=3000.0, ter=None),
        _row(4, ret=None, flow=None, nav=None, ter=2.0),
    ]
    s = peer_stats(rows, 1, "36M")
    assert s["count"] == 4
    assert (s["count_return"], s["count_flow"], s["count_nav"], s["count_ter"]) == (2, 1, 3, 3)
    assert s["rank_return"] == 2  # 12 % is ahead of 10 %
    assert s["rank_flow"] == 1
    assert s["rank_nav"] == 3
    assert s["rank_ter"] == 2  # TER: lower is better, 1.0 % is ahead of 1.5 %
    assert s["median_return_total_pct"] == 11.0
    assert s["median_nav_mln"] == 2000.0
    assert s["flow_mln"] == 5.0


def test_no_flow_data_gives_null_total_and_rank():
    rows = [_row(1, ret=3.0), _row(2, ret=4.0)]
    s = peer_stats(rows, 1, "1M")
    assert s["flow_mln"] is None and s["count_flow"] == 0 and s["rank_flow"] is None
    assert s["rank_return"] == 2 and s["count_return"] == 2


def test_fund_without_value_has_no_rank():
    rows = [_row(1), _row(2, ret=4.0)]
    s = peer_stats(rows, 1, "36M")
    assert s["rank_return"] is None and s["count_return"] == 1
    assert s["median_return_total_pct"] == 4.0


def test_ties_share_the_best_place():
    rows = [_row(1, ret=5.0), _row(2, ret=5.0), _row(3, ret=7.0)]
    assert peer_stats(rows, 1, "12M")["rank_return"] == 2
    assert peer_stats(rows, 2, "12M")["rank_return"] == 2
