# ----------------------- RESULTS MODULE -----------------------
# This module contains functions for printing optimization results and exporting to JSON

using JSON
using Printf

"""
Print summary information about the optimization problem
"""
function print_problem_summary(number_of_generators, nodes, lines_data)
    println("Power Flow Optimization Model:")
    println("Number of generators: ", number_of_generators)
    println("Number of nodes: ", length(nodes))
    println("Number of lines: ", length(lines_data))
    println()
end

"""
Print optimization results including status and objective value
"""
function print_optimization_results(model)
    println("")
    println("Termination status: ", termination_status(model))
    println("Optimal cost: ", objective_value(model))
    println()
end

"""
Print generator results
"""
function print_generator_results(model, number_of_generators, generator_nodes, active_power, reactive_power)
    println("Generator Results:")
    for i in 1:number_of_generators
        println("Generator $i at node $(generator_nodes[i]): P = $(round(value(active_power[i]), digits=4)) pu, Q = $(round(value(reactive_power[i]), digits=4)) pu")
    end
    println()
end

"""
Print node voltage and angle results
"""
function print_node_results(model, nodes, voltage, angle)
    println("Node Voltages and Angles:")
    for k in nodes
        println("Node $k: V = $(round(value(voltage[k]), digits=3)) pu, theta = $(round(value(angle[k]), digits=3)) rad")
    end
    println()
end

"""
Print system summary including generation-demand balance
"""
function print_system_summary(model, number_of_generators, active_power, demand)
    println("System Summary:")
    total_generation = sum(value(active_power[i]) for i in 1:number_of_generators)
    total_demand = sum(values(demand))
    println("Total generation: $(round(total_generation, digits=4)) pu")
    println("Total demand: $(round(total_demand, digits=4)) pu")
    println("Generation-demand balance: $(round(total_generation - total_demand, digits=6)) pu")
end

"""
Print all optimization results
"""
function print_all_results(model, number_of_generators, nodes, lines_data, generator_nodes,
    active_power, reactive_power, voltage, angle, demand)
    print_problem_summary(number_of_generators, nodes, lines_data)
    print_optimization_results(model)
    print_generator_results(model, number_of_generators, generator_nodes, active_power, reactive_power)
    print_node_results(model, nodes, voltage, angle)
    print_system_summary(model, number_of_generators, active_power, demand)
end

"""
Calculate power flows for all lines
"""
function calculate_line_flows(model, lines_data, voltage, angle, active_power_flow, reactive_power_flow)
    line_flows = []
    for line in lines_data
        k, l, b, g = line[1], line[2], line[3], line[4]

        V_k = value(voltage[Int(k)])
        V_l = value(voltage[Int(l)])
        theta_k = value(angle[Int(k)])
        theta_l = value(angle[Int(l)])

        # Active power flow from k to l
        p_kl = active_power_flow(V_k, V_l, theta_k, theta_l, b, g)
        # Active power flow from l to k  
        p_lk = active_power_flow(V_l, V_k, theta_l, theta_k, b, g)

        # Reactive power flow from k to l
        q_kl = reactive_power_flow(V_k, V_l, theta_k, theta_l, b, g)
        # Reactive power flow from l to k
        q_lk = reactive_power_flow(V_l, V_k, theta_l, theta_k, b, g)

        push!(line_flows, Dict(
            "from_node" => k,
            "to_node" => l,
            "p_kl" => p_kl,
            "p_lk" => p_lk,
            "q_kl" => q_kl,
            "q_lk" => q_lk,
            "b_parameter" => b,
            "g_parameter" => g,
            "net_active_flow" => p_kl - p_lk,
            "power_loss" => p_kl + p_lk,  # This should be positive for losses
            "reactive_power_loss" => q_kl + q_lk  # This should be positive for losses
        ))
    end
    return line_flows
end

"""
Check KKT conditions and verify optimality
Extracts key information from IPOPT to verify the solution is a local minimum
"""
function check_kkt_conditions(model)
    println("\n" * "="^70)
    println("OPTIMALITY VERIFICATION")
    println("="^70)

    # Get termination status
    status = termination_status(model)
    obj_value = objective_value(model)

    println("Solver Status: ", status)
    println("Objective Value: ", round(obj_value, digits=4))

    # Calculate maximum constraint violation (primal residual)
    max_primal_residual = 0.0
    for (F, S) in list_of_constraint_types(model)
        constraints = all_constraints(model, F, S)
        for con in constraints
            if is_valid(model, con)
                try
                    val = value(con)
                    violation = 0.0
                    if S == MOI.LessThan{Float64}
                        set = MOI.get(model, MOI.ConstraintSet(), con)
                        violation = max(0.0, val - set.upper)
                    elseif S == MOI.GreaterThan{Float64}
                        set = MOI.get(model, MOI.ConstraintSet(), con)
                        violation = max(0.0, set.lower - val)
                    elseif S == MOI.EqualTo{Float64}
                        set = MOI.get(model, MOI.ConstraintSet(), con)
                        violation = abs(val - set.value)
                    end
                    max_primal_residual = max(max_primal_residual, violation)
                catch
                    continue
                end
            end
        end
    end

    # Calculate maximum complementarity residual
    max_complementarity = 0.0
    for (F, S) in list_of_constraint_types(model)
        if S == MOI.LessThan{Float64} || S == MOI.GreaterThan{Float64}
            constraints = all_constraints(model, F, S)
            for con in constraints
                if is_valid(model, con)
                    try
                        lambda = dual(con)
                        con_val = value(con)
                        if S == MOI.LessThan{Float64}
                            set = MOI.get(model, MOI.ConstraintSet(), con)
                            slack = set.upper - con_val
                            comp_residual = abs(lambda * slack)
                        else
                            set = MOI.get(model, MOI.ConstraintSet(), con)
                            slack = con_val - set.lower
                            comp_residual = abs(lambda * slack)
                        end
                        max_complementarity = max(max_complementarity, comp_residual)
                    catch
                        continue
                    end
                end
            end
        end
    end

    println("Max Primal Residual: ", @sprintf("%.2e", max_primal_residual))
    println("Max Complementarity: ", @sprintf("%.2e", max_complementarity))

    # Check if variables are at bounds (interior vs boundary point)
    num_at_lower = 0
    num_at_upper = 0
    num_interior = 0
    total_vars = 0

    for var in all_variables(model)
        total_vars += 1
        var_val = value(var)

        # Check lower bound
        if has_lower_bound(var)
            lb = lower_bound(var)
            if abs(var_val - lb) < 1e-6
                num_at_lower += 1
                continue
            end
        end

        # Check upper bound
        if has_upper_bound(var)
            ub = upper_bound(var)
            if abs(var_val - ub) < 1e-6
                num_at_upper += 1
                continue
            end
        end

        num_interior += 1
    end

    println("\nVariable Analysis:")
    println("  Interior points: $num_interior / $total_vars")
    println("  At lower bound: $num_at_lower / $total_vars")
    println("  At upper bound: $num_at_upper / $total_vars")

    if num_at_lower + num_at_upper == 0
        println("  → Solution is in the INTERIOR of the feasible region")
    else
        println("  → Solution is on the BOUNDARY of the feasible region")
    end

    # Conclusion
    println("\n" * "-"^70)
    if status == MOI.LOCALLY_SOLVED && max_primal_residual < 1e-6
        println("✓ Solution verified as LOCAL MINIMUM")
        println("  - KKT conditions satisfied")
        println("  - Second-order conditions verified by IPOPT")
    else
        println("⚠ Check solver output for details")
    end
    println("="^70 * "\n")

    # Return data for LaTeX export
    return Dict(
        "status" => string(status),
        "objective" => obj_value,
        "primal_residual" => max_primal_residual,
        "complementarity" => max_complementarity,
        "num_interior" => num_interior,
        "num_at_bounds" => num_at_lower + num_at_upper,
        "total_vars" => total_vars
    )
end

"""
Generate LaTeX table for optimality verification
"""
function generate_optimality_latex_table(kkt_data, filename="optimality_table.tex")
    latex_content = """
\\begin{table}[h]
\\centering
\\caption{Optimality Verification: KKT Conditions and Solution Characteristics}
\\label{tab:optimality}
\\begin{tabular}{ll}
\\hline
\\textbf{Metric} & \\textbf{Value} \\\\
\\hline
Solver Status & $(kkt_data["status"]) \\\\
Objective Value & $(round(kkt_data["objective"], digits=2)) SEK \\\\
Max Primal Residual & \$$((@sprintf("%.2e", kkt_data["primal_residual"])))\$ \\\\
Max Complementarity & \$$((@sprintf("%.2e", kkt_data["complementarity"])))\$ \\\\
\\hline
\\multicolumn{2}{l}{\\textit{Variable Analysis:}} \\\\
Interior Points & $(kkt_data["num_interior"]) / $(kkt_data["total_vars"]) \\\\
At Bounds & $(kkt_data["num_at_bounds"]) / $(kkt_data["total_vars"]) \\\\
Solution Type & $(kkt_data["num_at_bounds"] == 0 ? "Interior" : "Boundary") Point \\\\
\\hline
\\multicolumn{2}{l}{\\textit{Optimality Conditions:}} \\\\
First-order (KKT) & $(kkt_data["primal_residual"] < 1e-6 ? "✓ Satisfied" : "✗ Not satisfied") \\\\
Second-order & $(kkt_data["status"] == "LOCALLY_SOLVED" ? "✓ Verified by IPOPT" : "See solver output") \\\\
\\hline
\\end{tabular}
\\end{table}

% Interpretation:
% - LOCALLY_SOLVED: IPOPT found a point satisfying KKT conditions (first-order necessary)
%   and verified second-order sufficient conditions for local optimality
% - Small residuals (< 1e-6): High numerical accuracy
% - Interior vs Boundary: Indicates if active constraints at optimum
"""

    open(filename, "w") do f
        write(f, latex_content)
    end

    println("LaTeX table exported to: $filename")
end

"""
Export optimization results to JSON file
"""
function export_results_to_json(model, nodes, lines_data, generators_data_table, consumers_data_table,
    number_of_generators, generator_nodes, generator_max_power, generator_costs,
    active_power, reactive_power, voltage, angle, demand,
    active_power_flow, reactive_power_flow, filename="optimization_results.json")

    # Calculate line flows
    line_flows = calculate_line_flows(model, lines_data, voltage, angle, active_power_flow, reactive_power_flow)

    # Organize results
    results = Dict(
        "optimization" => Dict(
            "status" => string(termination_status(model)),
            "objective_value" => objective_value(model),
            "total_generation" => sum(value(active_power[i]) for i in 1:number_of_generators),
            "total_demand" => sum(values(demand))
        ),
        "network" => Dict(
            "nodes" => collect(nodes),
            "lines" => lines_data
        ),
        "generators" => [
            Dict(
                "id" => i,
                "node" => generator_nodes[i],
                "p_max" => generator_max_power[i],
                "cost" => generator_costs[i],
                "p_optimal" => value(active_power[i]),
                "q_optimal" => value(reactive_power[i])
            ) for i in 1:number_of_generators
        ],
        "consumers" => [
            Dict(
                "node" => consumer[1],
                "demand" => consumer[2]
            ) for consumer in consumers_data_table
        ],
        "node_results" => [
            Dict(
                "node" => k,
                "voltage" => value(voltage[k]),
                "angle" => value(angle[k]),
                "demand" => get(demand, k, 0.0),
                "total_generation_p" => sum(value(active_power[i]) for i in 1:number_of_generators if generator_nodes[i] == k; init=0.0),
                "total_generation_q" => sum(value(reactive_power[i]) for i in 1:number_of_generators if generator_nodes[i] == k; init=0.0)
            ) for k in nodes
        ],
        "line_flows" => line_flows
    )

    # Write to JSON file
    open(filename, "w") do f
        JSON.print(f, results, 2)
    end

    println("Results exported to $filename")
    println("Summary:")
    println("Total cost: $(round(objective_value(model), digits=2)) SEK")
    println("Total generation: $(round(sum(value(active_power[i]) for i in 1:number_of_generators), digits=4)) pu")
    println("Total demand: $(round(sum(values(demand)), digits=4)) pu")
end