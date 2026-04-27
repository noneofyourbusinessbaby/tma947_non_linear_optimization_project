def plot_reactive_power_network(results):
    """Create the network visualization for reactive power flow (q_kl) using NetworkX."""
    G, gen_by_node, consumer_by_node = create_power_network_graph(results)
    fig, ax = plt.subplots(1, 1, figsize=(16, 12))
    layouts = {
        'spring': nx.spring_layout(G, k=4, iterations=100, seed=42),
        'kamada_kawai': nx.kamada_kawai_layout(G),
        'circular': nx.circular_layout(G),
    }
    pos = layouts['spring']
    node_colors = {
        'generator': '#228B22',
        'consumer': '#DC143C',
        'mixed': '#9932CC',
    }
    node_color_list = []
    node_size_list = []
    for node in G.nodes():
        node_type = G.nodes[node]['node_type']
        node_color_list.append(node_colors[node_type])
        if node_type == 'mixed':
            node_size_list.append(800)
        elif node_type == 'generator':
            node_size_list.append(700)
        elif node_type == 'consumer':
            node_size_list.append(600)
    # Draw edges with arrows and thickness proportional to reactive power flow (q_kl)
    edge_weights = []
    for edge in G.edges():
        q_kl = G.edges[edge]['q_kl']
        edge_weights.append(abs(q_kl) * 15 + 1)
    nx.draw_networkx_edges(G, pos, width=edge_weights, edge_color='gray', alpha=0.6, ax=ax)
    draw_reactive_power_flow_arrows(ax, G, pos)
    nx.draw_networkx_nodes(G, pos, node_color=node_color_list, node_size=node_size_list, alpha=0.9, edgecolors='black', linewidths=2, ax=ax)
    nx.draw_networkx_labels(G, pos, font_size=10, font_weight='bold', font_color='white', ax=ax)
    add_node_annotations(ax, G, pos)
    
    # Calculate thresholds for legend
    high_threshold, medium_threshold = get_flow_color_thresholds(G, 'q_kl')
    
    legend_elements = [
        mpatches.Patch(color=node_colors['generator'], label='Generator Node'),
        mpatches.Patch(color=node_colors['consumer'], label='Consumer Node'),
        mpatches.Patch(color=node_colors['mixed'], label='Mixed Node'),
        plt.Line2D([0], [0], color='#FF6347', linewidth=3, label=f'High Reactive Flow (≥{high_threshold:.5f})'),
        plt.Line2D([0], [0], color='#4169E1', linewidth=2, label=f'Medium Reactive Flow (≥{medium_threshold:.5f})'),
        plt.Line2D([0], [0], color='#32CD32', linewidth=1, label=f'Low Reactive Flow (<{medium_threshold:.5f})'),
    ]
    ax.legend(handles=legend_elements, loc='best', fontsize=9, framealpha=0.9)
    ax.set_aspect('equal')
    ax.axis('off')
    return fig, ax

def get_flow_color_thresholds(G, flow_key):
    """Calculate dynamic color thresholds based on flow magnitudes in the graph.
    
    Returns thresholds for high, medium, and low flow categorization.
    Uses percentile-based approach to ensure good color distribution.
    """
    flow_magnitudes = [abs(G.edges[edge][flow_key]) for edge in G.edges()]
    
    if not flow_magnitudes or all(f == 0 for f in flow_magnitudes):
        return 0.001, 0.0001  # Default thresholds if no flow
    
    # Calculate percentiles for dynamic thresholds
    high_threshold = np.percentile(flow_magnitudes, 66)  # Top 33%
    medium_threshold = np.percentile(flow_magnitudes, 33)  # Next 33%
    
    # Ensure thresholds are different
    if high_threshold == medium_threshold:
        high_threshold = medium_threshold * 1.5 + 0.001
    
    return high_threshold, medium_threshold

def get_color_and_width(flow_magnitude, high_threshold, medium_threshold):
    """Get color and width based on flow magnitude and thresholds."""
    if flow_magnitude >= high_threshold:
        color = '#FF6347'  # High flow (red)
        width = 3
    elif flow_magnitude >= medium_threshold:
        color = '#4169E1'  # Medium flow (blue)
        width = 2
    else:
        color = '#32CD32'  # Low flow (green)
        width = 1
    return color, width

def draw_reactive_power_flow_arrows(ax, G, pos):
    """Draw arrows showing the direction and magnitude of reactive power flows (q_kl)."""
    import matplotlib.patches as patches
    
    # Calculate dynamic color thresholds
    high_threshold, medium_threshold = get_flow_color_thresholds(G, 'q_kl')
    
    for edge in G.edges():
        from_node, to_node = edge
        q_kl = G.edges[edge]['q_kl']
        if q_kl >= 0:
            start_pos = pos[from_node]
            end_pos = pos[to_node]
        else:
            start_pos = pos[to_node]
            end_pos = pos[from_node]
        flow_magnitude = abs(q_kl)

        dx = end_pos[0] - start_pos[0]
        dy = end_pos[1] - start_pos[1]
        length = np.sqrt(dx**2 + dy**2)
        margin = 0.05
        start_x = start_pos[0] + margin * dx / length
        start_y = start_pos[1] + margin * dy / length
        end_x = end_pos[0] - margin * dx / length
        end_y = end_pos[1] - margin * dy / length
        
        # Get color and width based on dynamic thresholds
        color, width = get_color_and_width(flow_magnitude, high_threshold, medium_threshold)
        
        arrow = patches.FancyArrowPatch(
            (start_x, start_y), (end_x, end_y),
            connectionstyle="arc3,rad=0",
            arrowstyle='->',
            mutation_scale=15 + abs(flow_magnitude) * 200,
            color=color,
            linewidth=width,
            alpha=0.8
        )
        ax.add_patch(arrow)
        mid_x = (start_x + end_x) / 2
        mid_y = (start_y + end_y) / 2
        ax.text(mid_x, mid_y, f'{flow_magnitude:.5f}',
                    fontsize=7, ha='center', va='center',
                    bbox=dict(boxstyle='round,pad=0.1',
                              facecolor='white', alpha=0.8, edgecolor='none'))

import json
import numpy as np
import matplotlib.pyplot as plt
import networkx as nx
from matplotlib.patches import FancyBboxPatch
import matplotlib.patches as mpatches

# Configure matplotlib for high-quality output
plt.rcParams.update({
    'font.size': 9,
    'font.family': 'serif',
    'figure.dpi': 300,
    'savefig.dpi': 300,
    'savefig.bbox': 'tight',
    'savefig.pad_inches': 0.1
})

def load_results():
    """Load optimization results from JSON file."""
    try:
        with open('optimization_results.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        print("Error: optimization_results.json file not found. You need to run the optimization first.")
        return None
    except json.JSONDecodeError:
        print("Error: Failed to decode JSON from optimization_results.json.")
        return None

def create_power_network_graph(results):
    """Create NetworkX graph with power system data."""
    G = nx.Graph()
    
    # Get data
    nodes_data = results['node_results']
    generators = results['generators']
    consumers = results['consumers']
    line_flows = results['line_flows']
    
    # Create dictionaries for easy lookup
    node_info = {node['node']: node for node in nodes_data}
    gen_by_node = {}
    for gen in generators:
        node = int(gen['node'])
        if node not in gen_by_node:
            gen_by_node[node] = []
        gen_by_node[node].append(gen)
    
    consumer_by_node = {int(cons['node']): cons['demand'] for cons in consumers}
    
    # Add nodes with attributes (remove transit nodes concept)
    for node_id, node_data in node_info.items():
        node_type = 'consumer'  # Default to consumer
        if node_id in gen_by_node and node_id in consumer_by_node:
            node_type = 'mixed'
        elif node_id in gen_by_node:
            node_type = 'generator'
        
        G.add_node(node_id, 
                   voltage=node_data['voltage'],
                   angle=node_data['angle'],
                   demand=node_data.get('demand', 0),
                   generation_p=node_data.get('total_generation_p', 0),
                   generation_q=node_data.get('total_generation_q', 0),
                   node_type=node_type)
    
    # Add edges with flow data
    for flow in line_flows:
        from_node = int(flow['from_node'])
        to_node = int(flow['to_node'])
        p_kl = flow.get('active_power_flow', flow.get('p_kl', flow.get('P_kl', None)))
        q_kl = flow.get('reactive_power_flow', flow.get('q_kl', flow.get('Q_kl', None)))
        power_loss = flow['power_loss']
        G.add_edge(from_node, to_node,
                   p_kl=p_kl,
                   q_kl=q_kl,
                   power_loss=power_loss,
                   weight=abs(p_kl) + 0.1)  # For layout purposes
    
    return G, gen_by_node, consumer_by_node

def plot_power_network(results):
    """Create the network visualization using NetworkX."""
    
    # Create the graph
    G, gen_by_node, consumer_by_node = create_power_network_graph(results)
    
    # Create figure with standard size
    fig, ax = plt.subplots(1, 1, figsize=(16, 12))
    
    # Use a better layout algorithm
    # Try multiple layouts and pick the best one
    layouts = {
        'spring': nx.spring_layout(G, k=4, iterations=100, seed=42),
        'kamada_kawai': nx.kamada_kawai_layout(G),
        'circular': nx.circular_layout(G),
    }
    
    # Use spring layout as it usually works well for power networks
    pos = layouts['spring']
    
    # Color and size mapping (remove transit nodes)
    node_colors = {
        'generator': '#228B22',    # Forest Green
        'consumer': '#DC143C',     # Crimson
        'mixed': '#9932CC',        # Dark Orchid
    }
    
    # Prepare node attributes for plotting
    node_color_list = []
    node_size_list = []
    
    for node in G.nodes():
        node_type = G.nodes[node]['node_type']
        node_color_list.append(node_colors[node_type])
        
        # Size based on importance (remove transit case)
        if node_type == 'mixed':
            node_size_list.append(800)
        elif node_type == 'generator':
            node_size_list.append(700)
        elif node_type == 'consumer':
            node_size_list.append(600)
    
    # Draw edges with arrows and thickness proportional to active power flow (p_kl)
    edge_weights = []
    for edge in G.edges():
        p_kl = G.edges[edge]['p_kl']
        edge_weights.append(abs(p_kl) * 15 + 1)  # Scale for visibility
    # Draw edges first (without arrows for now, we'll add custom arrows)
    nx.draw_networkx_edges(G, pos, width=edge_weights, edge_color='gray', 
                          alpha=0.6, ax=ax)
    # Draw custom arrows for active power flow direction
    draw_power_flow_arrows(ax, G, pos)
    
    # Draw nodes
    nx.draw_networkx_nodes(G, pos, node_color=node_color_list, 
                          node_size=node_size_list, alpha=0.9, 
                          edgecolors='black', linewidths=2, ax=ax)
    
    # Draw node labels
    nx.draw_networkx_labels(G, pos, font_size=10, font_weight='bold', 
                           font_color='white', ax=ax)
    
    # Add direct node annotations
    add_node_annotations(ax, G, pos)
    
    # Calculate thresholds for legend
    high_threshold, medium_threshold = get_flow_color_thresholds(G, 'p_kl')
    
    # Create legend (keep only color indices)
    legend_elements = [
        mpatches.Patch(color=node_colors['generator'], label='Generator Node'),
        mpatches.Patch(color=node_colors['consumer'], label='Consumer Node'),
        mpatches.Patch(color=node_colors['mixed'], label='Mixed Node'),
        plt.Line2D([0], [0], color='#FF6347', linewidth=3, label=f'High Power Flow (≥{high_threshold:.5f})'),
        plt.Line2D([0], [0], color='#4169E1', linewidth=2, label=f'Medium Power Flow (≥{medium_threshold:.5f})'),
        plt.Line2D([0], [0], color='#32CD32', linewidth=1, label=f'Low Power Flow (<{medium_threshold:.5f})'),
    ]
    
    ax.legend(handles=legend_elements, loc='best', fontsize=9, framealpha=0.9)
    
    ax.set_aspect('equal')
    ax.axis('off')
    
    return fig, ax

def draw_power_flow_arrows(ax, G, pos):
    """Draw arrows showing the direction and magnitude of NET power flows.
    
    Note: We plot NET flow = P_ij - P_ji where:
    - P_ij = power flowing from node i to node j
    - P_ji = power flowing from node j to node i
    - Net flow direction shows which direction dominates
    """
    import matplotlib.patches as patches
    
    # Calculate dynamic color thresholds
    high_threshold, medium_threshold = get_flow_color_thresholds(G, 'p_kl')
    
    for edge in G.edges():
        from_node, to_node = edge
        p_kl = G.edges[edge]['p_kl']
        # Arrow always from from_node to to_node, magnitude is p_kl
        if p_kl >= 0:
            start_pos = pos[from_node]
            end_pos = pos[to_node]
        else:
            start_pos = pos[to_node]
            end_pos = pos[from_node]

        flow_magnitude = abs(p_kl)
        # Calculate arrow properties
        dx = end_pos[0] - start_pos[0]
        dy = end_pos[1] - start_pos[1]
        length = np.sqrt(dx**2 + dy**2)
        # Adjust start and end points to not overlap with nodes
        margin = 0.05
        start_x = start_pos[0] + margin * dx / length
        start_y = start_pos[1] + margin * dy / length
        end_x = end_pos[0] - margin * dx / length
        end_y = end_pos[1] - margin * dy / length
        
        # Get color and width based on dynamic thresholds
        color, width = get_color_and_width(flow_magnitude, high_threshold, medium_threshold)
        
        # Draw arrow
        arrow = patches.FancyArrowPatch(
            (start_x, start_y), (end_x, end_y),
            connectionstyle="arc3,rad=0",
            arrowstyle='->',
            mutation_scale=15 + abs(flow_magnitude) * 200,
            color=color,
            linewidth=width,
            alpha=0.8
        )
        ax.add_patch(arrow)
        # Add flow value as label
        mid_x = (start_x + end_x) / 2
        mid_y = (start_y + end_y) / 2
        ax.text(mid_x, mid_y, f'{flow_magnitude:.3f}',
                fontsize=7, ha='center', va='center',
                bbox=dict(boxstyle='round,pad=0.1',
                            facecolor='white', alpha=0.8, edgecolor='none'))

def add_node_annotations(ax, G, pos):
    """Add voltage and power information directly next to each node."""
    
    for node in G.nodes():
        x, y = pos[node]
        voltage = G.nodes[node]['voltage']
        angle = G.nodes[node]['angle']
        node_type = G.nodes[node]['node_type']
        
        # Create annotation text (remove transit node case)
        gen_p = G.nodes[node]['generation_p']
        demand = G.nodes[node]['demand']
        if gen_p > 0.001 and demand > 0.001:
            annotation = f'v={voltage:.3f}\nθ={angle:.5f}' #P_gen={gen_p:.3f}\nP_dem={demand:.3f}
        elif gen_p > 0.001:
            annotation = f'v={voltage:.3f}\nθ={angle:.5f}'  # P_gen={gen_p:.3f}
        elif demand > 0.001:
            annotation = f'v={voltage:.3f}\nθ={angle:.5f}'  # P_dem={demand:.3f}
        else:
            annotation = f'v={voltage:.3f}\nθ={angle:.5f}'

        # Position annotation to avoid overlap with node
        offset_x = 0.08
        offset_y = 0.08
        
        ax.annotate(annotation, 
                   xy=(x, y), 
                   xytext=(x + offset_x, y + offset_y),
                   fontsize=7,
                   ha='left', va='bottom',
                   bbox=dict(boxstyle='round,pad=0.2', 
                            facecolor='white', alpha=0.9, edgecolor='gray'),
                   arrowprops=dict(arrowstyle='-', color='gray', alpha=0.5))


def main():
    """Main function to create and save the visualization."""
    
    print("Loading optimization results...")
    results = load_results()
    
    print("Creating professional network visualization (active power)...")
    fig, ax = plot_power_network(results)
    print("Saving active power flow figure...")
    fig.savefig('power_flow_network_v2.pdf', format='pdf', dpi=300, bbox_inches='tight')
    fig.savefig('power_flow_network_v2.png', format='png', dpi=300, bbox_inches='tight')
    print("Professional network visualization saved as 'power_flow_network_v2.pdf' and 'power_flow_network_v2.png'")
    print("Creating professional network visualization (reactive power)...")
    fig2, ax2 = plot_reactive_power_network(results)
    print("Saving reactive power flow figure...")
    fig2.savefig('power_flow_network_reactive.pdf', format='pdf', dpi=300, bbox_inches='tight')
    fig2.savefig('power_flow_network_reactive.png', format='png', dpi=300, bbox_inches='tight')
    print("Reactive power network visualization saved as 'power_flow_network_reactive.pdf' and 'power_flow_network_reactive.png'")
    print("Figures are ready for LaTeX embedding!")
    plt.show()

if __name__ == "__main__":
    main()