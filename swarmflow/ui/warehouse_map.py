"""Plotly rendering for a projected warehouse frame."""

from collections import Counter
from math import hypot

import plotly.graph_objects as go

from swarmflow.domain import ZoneMap
from swarmflow.replay import ReplayDecision, ReplayFrame, ReplayPicker

ORANGE = "#E95408"
CHARCOAL = "#171717"


def build_warehouse_map(
    zone: ZoneMap,
    frame: ReplayFrame,
    picker_id: str | None,
    decision: ReplayDecision | None,
) -> go.Figure:
    nodes = {node.node_id: (node.x_mm / 1000, node.y_mm / 1000) for node in zone.nodes}
    capacities = {gate.gate_id: gate.capacity for gate in zone.gates}
    gate_sizes = Counter(edge.gate_id for edge in zone.edges)
    directions = {(edge.from_node_id, edge.to_node_id) for edge in zone.edges}
    route = set(decision.edge_ids) if decision else set()
    figure = go.Figure()
    edge_points: dict[str, tuple[float, float]] = {}
    legend_labels: set[str] = set()

    # The frame contains only decisions reached by the cursor, in event order.
    latest = {
        item.node_id: {"decision_id": item.decision_id}
        for item in frame.decisions
        if item.node_id is not None
    }

    # Draw highlighted directions on top of adjacent open edges.
    for edge in sorted(zone.edges, key=lambda edge: edge.edge_id in route):
        start_x, start_y = nodes[edge.from_node_id]
        end_x, end_y = nodes[edge.to_node_id]
        dx, dy = end_x - start_x, end_y - start_y
        shared = gate_sizes[edge.gate_id] > 1
        distance = hypot(dx, dy)
        # Opposite arrows need separate space even when lanes use distinct gates.
        opposing = (edge.to_node_id, edge.from_node_id) in directions
        offset = min(0.18, distance / 10) / distance if opposing and distance else 0
        start_x, end_x = start_x - dy * offset, end_x - dy * offset
        start_y, end_y = start_y + dx * offset, end_y + dx * offset
        edge_points[edge.edge_id] = ((start_x + end_x) / 2, (start_y + end_y) / 2)

        closed = edge.edge_id in frame.closed_edge_ids
        selected = edge.edge_id in route
        if closed:
            label, color = "Closed edge", CHARCOAL
        elif selected:
            label, color = "Selected route", ORANGE
        else:
            label, color = "Open edge", "#818181"

        share_label = "shared gate" if shared else "single directed edge"
        figure.add_scatter(
            x=[start_x, start_x + dx * 0.62, end_x],
            y=[start_y, start_y + dy * 0.62, end_y],
            mode="lines+markers",
            # Plotly can hit an invisible endpoint before the junction marker.
            customdata=[
                latest.get(edge.from_node_id),
                None,
                latest.get(edge.to_node_id),
            ],
            name=label,
            legendgroup=label,
            showlegend=label not in legend_labels,
            line={
                "color": color,
                "width": 5 if selected else 2,
                "dash": "dash" if closed else "solid",
            },
            marker={
                "symbol": "arrow",
                "size": [0, 12, 0],
                "angleref": "previous",
                "color": color,
            },
            hovertemplate=(
                f"{edge.from_node_id} → {edge.to_node_id} ({edge.edge_id})<br>"
                f"{edge.gate_id} ({share_label}, capacity {capacities[edge.gate_id]})<br>"
                f"{edge.length_mm / 1000:g} m | {'Closed' if closed else 'Open'}"
                "<extra></extra>"
            ),
        )
        legend_labels.add(label)

    x, y = zip(*nodes.values(), strict=True) if nodes else ((), ())
    figure.add_scatter(
        x=x,
        y=y,
        text=list(nodes),
        customdata=[latest.get(node) for node in nodes],
        mode="markers+text",
        name="Junction",
        showlegend=False,
        textposition="bottom center",
        marker={"size": 9, "color": CHARCOAL},
        hovertemplate=[
            "%{text} · Inspect latest decision<extra></extra>"
            if node in latest
            else "%{text} · No decision yet<extra></extra>"
            for node in nodes
        ],
    )

    target_node = decision.target_node_id if decision else None
    if target_node in nodes:
        target_x, target_y = nodes[target_node]
        figure.add_scatter(
            x=[target_x],
            y=[target_y],
            mode="markers",
            name="Target",
            customdata=[latest.get(target_node)],
            marker={
                "symbol": "diamond-open",
                "size": 25,
                "color": CHARCOAL,
                "line": {"width": 3},
            },
            hovertemplate=f"Target {target_node}<extra></extra>",
        )

    # A marker on a traversal denotes the occupied edge, with no interpolated position.
    for picker in frame.pickers:
        position = (
            edge_points.get(picker.edge_id)
            if picker.node_id is None
            else nodes.get(picker.node_id)
        )
        if position is None:
            continue
        selected = picker.picker_id == picker_id
        location = describe_picker(picker, zone)
        figure.add_scatter(
            x=[position[0]],
            y=[position[1]],
            mode="markers+text",
            text=[picker.picker_id],
            textposition="top center",
            customdata=[picker.picker_id],
            marker={
                "size": 16 if selected else 12,
                "color": ORANGE if selected else "#696969",
                "line": {"color": "white", "width": 1.5},
            },
            name="Picker",
            showlegend=False,
            hovertemplate=f"{picker.picker_id} | {location}<extra></extra>",
        )

    figure.update_layout(
        clickmode="event+select",
        dragmode="pan",
        hovermode="closest",
        uirevision=zone.graph_digest,
        legend={"orientation": "h", "y": 1.04, "yanchor": "bottom"},
        margin={"l": 12, "r": 12, "t": 44, "b": 12},
        height=350,
    )
    figure.update_xaxes(title="X (m)", constrain="domain", zeroline=False)
    figure.update_yaxes(title="Y (m)", scaleanchor="x", scaleratio=1, zeroline=False)
    return figure


def describe_picker(picker: ReplayPicker, zone: ZoneMap) -> str:
    edge = next((edge for edge in zone.edges if edge.edge_id == picker.edge_id), None)
    if edge is not None:
        return f"{picker.status} | {edge.from_node_id} to {edge.to_node_id} | {edge.gate_id}"
    if picker.node_id is not None:
        return f"{picker.status} | {picker.node_id}"
    return "Location unavailable"
