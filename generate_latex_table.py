#!/usr/bin/env python3
"""
Script to generate LaTeX tables from optimization results JSON
"""

import json
import math

def load_optimization_results(json_file):
    """Load optimization results from JSON file."""
    with open(json_file, 'r') as f:
        return json.load(f)

def format_scientific_notation(value, precision=1):
    """Format small values in scientific notation for LaTeX."""
    if abs(value) < 1e-3 and value != 0:
        # Convert to scientific notation
        exp = int(f"{value:.2e}".split('e')[1])
        mantissa = value / (10 ** exp)
        # Round mantissa to specified precision
        mantissa = round(mantissa, precision)
        return f"${mantissa} \\times 10^{{{exp}}}$"
    elif abs(value) < 1e-10:  # Very small values, treat as zero
        return "0.000"
    else:
        return f"{value:.3f}"

def format_angle_degrees(angle_rad):
    """Convert angle from radians to degrees and format."""
    angle_deg = angle_rad * 180 / math.pi
    return f"{angle_deg:.2f}"

def generate_generator_table(generators):
    """Generate LaTeX table for generators with parameters and variables grouped."""
    
    # Table header with grouped columns - clearly separating parameters and variables
    latex_table = r"""
\begin{table}[H]
    \centering
    \begin{tabular}{c|c|ccc|cc|c}
        \toprule
        \multirow{3}{*}{ID} & \multirow{3}{*}{Node} & \multicolumn{3}{c|}{Parameters} & \multicolumn{3}{c}{Variables (Optimal)} \\
        \cmidrule(lr){3-5} \cmidrule(lr){6-8}
        & & \multicolumn{3}{c|}{Capacity \& Cost} & \multicolumn{2}{c|}{Power Output} & \multirow{2}{*}{\shortstack{Active Power \\ Utilization [\%]}} \\
        \cmidrule(lr){3-5} \cmidrule(lr){6-7}
        & & $P_i^{\max}$ [pu] & $Q_i^{\max}$ [pu] & $c_i$ [SEK/pu] & $P_i$ [pu] & $Q_i$ [pu] & \\
        \midrule
"""
    
    # Sort generators by ID for consistent ordering
    sorted_generators = sorted(generators, key=lambda x: x['id'])
    
    # Generate table rows
    for gen in sorted_generators:
        gen_id = f"$G_{gen['id']}$"
        node = int(gen['node'])
        p_max = f"{gen['p_max']:.2f}"
        q_max = f"{gen['p_max'] * 0.0003:.5f}"  # 0.03% of active max capacity
        cost = int(gen['cost'])
        
        # Handle very small active power values (essentially zero)
        if abs(gen['p_optimal']) < 1e-8:
            p_val = "0.000"
            utilization = "0.00"
        else:
            p_val = f"{gen['p_optimal']:.3f}"
            utilization = f"{(gen['p_optimal'] / gen['p_max']) * 100:.1f}"
        
        q_val = format_scientific_notation(gen['q_optimal'])
        
        latex_table += f"        {gen_id:<9} & {node:<4} & {p_max:<10} & {q_max:<12} & {cost:<10} & {p_val:<10} & {q_val:<22} & {utilization:<10} \\\\\n"
    
    # Table footer
    latex_table += r"""        \bottomrule
    \end{tabular}
    \caption{Generator parameters and optimal outputs. Parameters include maximum active power capacity ($P_i^{\max}$), maximum reactive power capacity ($Q_i^{\max} = 0.03\% \times P_i^{\max}$), and generation cost ($c_i$). Variables show the optimal active power ($P_i$) and reactive power ($Q_i$). Active Power Utilization represents the ratio $P_i / P_i^{\max} \times 100\%$.}
    \label{tab:gen}
\end{table}
"""
    
    return latex_table

def generate_demand_table(node_results):
    """Generate LaTeX table for demand (parameters)."""
    
    # Table header with parameters grouping for consistency
    latex_table = r"""
\begin{table}[H]
    \centering
    \begin{tabular}{c|c|c}
        \toprule
        \multirow{2}{*}{Consumer} & \multicolumn{2}{c}{Parameters} \\
        \cmidrule(lr){2-3}
        & Node & Demand $D_k$ [pu] \\
        \midrule
"""
    
    # Sort nodes by node number and filter only nodes with demand
    sorted_nodes = sorted(node_results, key=lambda x: x['node'])
    nodes_with_demand = [n for n in sorted_nodes if n['demand'] > 0]
    
    # Generate table rows
    for idx, node in enumerate(nodes_with_demand, start=1):
        consumer_id = f"$C_{idx}$"
        node_num = int(node['node'])
        demand = f"{node['demand']:.3f}"
        
        latex_table += f"        {consumer_id:<10} & {node_num:<4} & {demand:<12} \\\\\n"
    
    # Table footer
    latex_table += r"""        \bottomrule
    \end{tabular}
    \caption{Consumer demand at each node (problem parameters).}
    \label{tab:demand}
\end{table}
"""
    
    return latex_table

def generate_node_voltage_table(node_results):
    """Generate LaTeX table for node voltages and angles (variables only)."""
    
    # Table header with variables grouping for consistency
    latex_table = r"""
\begin{table}[H]
    \centering
    \begin{tabular}{c|cc}
        \toprule
        \multirow{2}{*}{Node} & \multicolumn{2}{c}{Variables (Optimal)} \\
        \cmidrule(lr){2-3}
        & Voltage $v_k$ [pu] & Angle $\theta_k$ [rad] \\
        \midrule
"""
    
    # Sort nodes by node number
    sorted_nodes = sorted(node_results, key=lambda x: x['node'])
    
    # Generate table rows
    for node in sorted_nodes:
        node_num = int(node['node'])
        voltage = f"{node['voltage']:.4f}"
        angle = f"{node['angle']:.4f}"
        
        latex_table += f"        {node_num:<4} & {voltage:<14} & {angle:<15} \\\\\n"
    
    # Table footer
    latex_table += r"""        \bottomrule
    \end{tabular}
    \caption{Node voltages and angles at optimum (decision variables).}
    \label{tab:nodes}
\end{table}
"""
    
    return latex_table

def generate_line_flows_table(line_flows):
    """Generate LaTeX table for line flows (active and reactive power) in condensed format."""
    
    # Sort lines by from_node, then to_node for consistent ordering
    sorted_lines = sorted(line_flows, key=lambda x: (x['from_node'], x['to_node']))
    
    # Table header with condensed columns
    latex_table = r"""\begin{table}[H]
    \centering
    \small
    \begin{tabular}{c|cc|cccc|cc}
        \toprule
        \multirow{2}{*}{Edge $(k,l)$} & \multicolumn{2}{c|}{Parameters} & \multicolumn{4}{c|}{Variables (Optimal)} & \multicolumn{2}{c|}{Losses [pu]} \\
        \cmidrule(lr){2-3} \cmidrule(lr){4-7} \cmidrule(lr){8-9}
        & $g_{kl}$ & $b_{kl}$ & $p_{kl}$ [pu] & $p_{lk}$ [pu] & $q_{kl}$ [pu] & $q_{lk}$ [pu] & $Active$ [pu] & $Reactive$ [pu] \\
        \midrule
"""
    
    # Generate table rows
    for line in sorted_lines:
        from_node = int(line['from_node'])
        to_node = int(line['to_node'])
        edge = f"$({from_node},{to_node})$"
        g_param = f"{line['g_parameter']:.2f}"
        b_param = f"{line['b_parameter']:.1f}"
        p_kl = f"{line['p_kl']:.3f}"
        p_lk = f"{line['p_lk']:.3f}"
        q_kl = format_scientific_notation(line['q_kl'], precision=1)
        q_lk = format_scientific_notation(line['q_lk'], precision=1)
        active_power_loss = format_scientific_notation(line['power_loss'], precision=1)
        reactive_power_loss = format_scientific_notation(line['reactive_power_loss'], precision=1)

        latex_table += f"        {edge} & {g_param} & {b_param} & {p_kl} & {p_lk} & {q_kl} & {q_lk} & {active_power_loss} & {reactive_power_loss} \\\\\n"
    # Table footer
    latex_table += r"""        \bottomrule
    \end{tabular}
    \caption{Transmission line parameters and optimal power flows. Parameters are conductance ($g_{kl}$) and susceptance ($b_{kl}$). Variables show active power flows ($p_{kl}$, $p_{lk}$), reactive power flows ($q_{kl}$, $q_{lk}$), and power loss at the optimal solution.}
    \label{tab:line_flows}
\end{table}
"""
    
    return latex_table

def main():
    # Load the optimization results
    results = load_optimization_results('optimization_results.json')
    
    # Generate all tables
    tables = {
        'generators': generate_generator_table(results['generators']),
        'demand': generate_demand_table(results['node_results']),
        'node_voltages': generate_node_voltage_table(results['node_results']),
        'line_flows': generate_line_flows_table(results['line_flows']),
    }
    
    # Print and save each table
    for table_name, latex_table in tables.items():
        print(f"\n{table_name.upper()} TABLE:")
        print("=" * 60)
        print(latex_table)
        
        # Save each table to a separate file
        filename = f'{table_name}_table.tex'
        with open(filename, 'w') as f:
            f.write(latex_table)
        print(f"Table saved to '{filename}'")
    
    # Also create a combined file with all tables
    combined_content = "\n\\clearpage\n".join(tables.values())
    with open('all_tables.tex', 'w') as f:
        f.write(combined_content)
    print(f"\nAll tables saved to 'all_tables.tex'")

if __name__ == "__main__":
    main()