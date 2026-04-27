# ----------------------- PACKAGE import -----------------------

using JuMP
import Ipopt

# ---------------- INCLUDE -----------------------
include("results.jl")

# ----------------------- DATA as defined in the project -----------------------

## We have chosen to report the data as presented in the instructions and then perform our own transformations
## for defining the constraints and variables in the model, otherwise it would be hard to follow up and we are more prone to errors.

# Network nodes we have 11 in total
nodes = 1:11

# Generators: (node, Pmax [pu], cost [SEK/pu])
generators_data_table = [
    [2, 0.02, 175.0],
    [2, 0.15, 100.0],
    [2, 0.08, 150.0],
    [3, 0.07, 150.0],
    [4, 0.04, 300.0],
    [5, 0.17, 350.0],
    [7, 0.17, 400.0],
    [9, 0.26, 300.0],
    [9, 0.05, 200.0]
]

# Consumers: (node, demand [pu])
consumers_data_table = [
    [1, 0.10],
    [4, 0.19],
    [6, 0.11],
    [8, 0.09],
    [9, 0.21],
    [10, 0.05],
    [11, 0.04]
]

# Network lines: [from_node, to_node, b_parameter, g_parameter]
# Note: b and g are symmetric, i.e., b_kl = b_lk and g_kl = g_lk
lines_data = [
    [1, 2, -20.1, 4.12],
    [1, 11, -22.3, 5.67],
    [2, 3, -16.8, 2.41],
    [2, 11, -17.2, 2.78],
    [3, 4, -11.7, 1.98],
    [3, 9, -19.4, 3.23],
    [4, 5, -10.8, 1.59],
    [5, 6, -12.3, 1.71],
    [5, 8, -9.2, 1.26],
    [6, 7, -13.9, 1.11],
    [7, 8, -8.7, 1.32],
    [7, 9, -11.3, 2.01],
    [8, 9, -7.7, 4.41],
    [9, 10, -13.5, 2.14],
    [10, 11, -26.7, 5.06]
]

voltage_min = 0.98  # Minimum voltage magnitude
voltage_max = 1.02  # Maximum voltage magnitude
reactive_factor = 0.03  # Reactive power limit as fraction of active power

# ----------------------- MODEL DEFINITION -----------------------
# Create the model object
model = Model(Ipopt.Optimizer)

# ----------------------- VARIABLE DEFINITION + BOUNDS CONSTRAINTS -----------------------

### VARIABLE voltage variables with bounds
@variable(model, voltage_min <= voltage[nodes] <= voltage_max)

### VARIABLE angle variables with bounds
@variable(model, -pi <= angle[nodes] <= pi)

### VARIABLE Active and reactive power variables with bounds
# Node : in our implementation generators are indexed by the order in the generators_data_table

# Number of total generators
number_of_generators = length(generators_data_table)
# Array of generator max power: index = generator => Pmax
generator_max_power = [gen[2] for gen in generators_data_table]
# Array of generator costs: index = generator => cost
generator_costs = [gen[3] for gen in generators_data_table]

@variable(model, 0 <= active_power[i=1:number_of_generators] <= generator_max_power[i])
@variable(model, -reactive_factor * generator_max_power[i] <= reactive_power[i=1:number_of_generators] <= reactive_factor * generator_max_power[i])


# ----------------------- CONSTRAINT DEFINITION -----------------------

# Create a single graph dictionary containing all edge information
# graph[k] = Dict(neighbor => (b_parameter, g_parameter))
graph = Dict{Int,Dict{Int,Tuple{Float64,Float64}}}()

# Initialize graph structure
for n in nodes
    graph[n] = Dict{Int,Tuple{Float64,Float64}}()
end

# Fill graph with line parameters (symmetric)
for line in lines_data
    k, l, b, g = line[1], line[2], line[3], line[4]
    graph[k][l] = (b, g)
    graph[l][k] = (b, g)  # symmetric
end


demand = Dict(n => 0.0 for n in nodes)
for consumer_row in consumers_data_table
    demand[consumer_row[1]] += consumer_row[2] # in case of multiple consumers at the same node (which is not the case here)
end

# Array of generator nodes: index = generator => node
generator_nodes = [gen[1] for gen in generators_data_table]

# Active and reactive power flow functions useful so we don't repeat the same code multiple times
function active_power_flow(V_k, V_l, theta_k, theta_l, b_kl, g_kl)
    """
    Returns the active power flow from node k to node l.
    """
    return V_k^2 * g_kl - V_k * V_l * g_kl * cos(theta_k - theta_l) - V_k * V_l * b_kl * sin(theta_k - theta_l)
end

function reactive_power_flow(V_k, V_l, theta_k, theta_l, b_kl, g_kl)
    """
    Returns the reactive power flow from node k to node l.
    """
    return -V_k^2 * b_kl + V_k * V_l * b_kl * cos(theta_k - theta_l) - V_k * V_l * g_kl * sin(theta_k - theta_l)
end

# Register the functions with the model for automatic differentiation
# this fix was proposed by chatGPT
register(model, :active_power_flow, 6, active_power_flow; autodiff=true)
register(model, :reactive_power_flow, 6, reactive_power_flow; autodiff=true)

# Power balance constraints for each node
for k in nodes
    # Active power balance constraint
    @NLconstraint(
        model,
        sum(active_power[i] for i in 1:number_of_generators if generator_nodes[i] == k) - demand[k] ==
        sum(
            active_power_flow(voltage[k], voltage[l], angle[k], angle[l], graph[k][l][1], graph[k][l][2])
            for l in keys(graph[k])
        ))

    # Reactive power balance constraint
    @NLconstraint(model,
        sum(reactive_power[i] for i in 1:number_of_generators if generator_nodes[i] == k) ==
        sum(
            reactive_power_flow(voltage[k], voltage[l], angle[k], angle[l], graph[k][l][1], graph[k][l][2])
            for l in keys(graph[k])
        )
    )

end

# ----------------------- OBJECTIVE FUNCTION DEFINITION -----------------------
## The objective is to minimize the total generation cost

@objective(model, Min, sum(generator_costs[i] * active_power[i] for i in 1:number_of_generators))

# ----------------------- OPTIMIZATION and RESULTS ----------------------------
# Print problem summary using results.jl function
print_problem_summary(number_of_generators, nodes, lines_data)

# Solve the optimization problem
println("Starting optimization...")
optimize!(model)


# Print all results using results.jl functions
print_all_results(model, number_of_generators, nodes, lines_data, generator_nodes,
    active_power, reactive_power, voltage, angle, demand)

# Export results to JSON file
export_results_to_json(model, nodes, lines_data, generators_data_table, consumers_data_table,
    number_of_generators, generator_nodes, generator_max_power, generator_costs,
    active_power, reactive_power, voltage, angle, demand,
    active_power_flow, reactive_power_flow)