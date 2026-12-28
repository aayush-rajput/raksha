"""Find accounts that collect money from many people and pass it on."""
import networkx as nx

DAY = 86_400


def build_graph(transfers):
    graph = nx.MultiDiGraph()
    for t in transfers:
        graph.add_edge(t["payer"], t["receiver"], amount=t["amount"], ts=t["ts"])
    return graph


def forwarded_share(graph, account):
    """Share of incoming money that left again within a day of the first receipt."""
    incoming = list(graph.in_edges(account, data=True))
    if not incoming:
        return 0.0
    first = min(d["ts"] for *_, d in incoming)
    money_in = sum(d["amount"] for *_, d in incoming)
    last = max(d["ts"] for *_, d in incoming)
    money_out = sum(d["amount"] for *_, d in graph.out_edges(account, data=True)
                    if first <= d["ts"] <= last + DAY)
    return min(money_out / money_in, 1.0)


def chain_from(graph, account, limit=4):
    """Follow the biggest onward transfer from one account to the next."""
    chain, seen = [account], {account}
    while len(chain) <= limit:
        onward = [(d["amount"], to) for _, to, d in graph.out_edges(chain[-1], data=True) if to not in seen]
        if not onward:
            break
        _, nxt = max(onward)
        chain.append(nxt)
        seen.add(nxt)
    return chain


def find(transfers, min_senders=3, min_share=0.6):
    graph = build_graph(transfers)
    found = []
    for account in graph.nodes:
        senders = {payer for payer, _ in graph.in_edges(account)}
        if len(senders) < min_senders:
            continue
        share = forwarded_share(graph, account)
        if share >= min_share:
            found.append({"account": account, "senders": len(senders),
                          "forwarded_share": round(share, 2), "chain": chain_from(graph, account)})
    return sorted(found, key=lambda m: -m["senders"])
