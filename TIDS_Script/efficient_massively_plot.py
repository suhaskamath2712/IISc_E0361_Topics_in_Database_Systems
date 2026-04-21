import matplotlib.pyplot as plt
import numpy as np

def calculate_metrics(max_relations):
    n = np.arange(2, max_relations + 1)
    
    evaluated_counter = 2 * (3.0**n - 1)
    ccp_counter = n * (2.0**(n - 1))
    
    return n, evaluated_counter, ccp_counter

def plot_chart(max_relations):
    N, evaluated, ccp = calculate_metrics(max_relations)

    # Setup the bar chart
    width = 0.35  # width of the bars
    fig, ax = plt.subplots(figsize=(16,9))

    # Create bars
    # We shift the x-positions slightly so bars don't overlap
    bars1 = ax.bar(N + width/2, evaluated, width, label='EvaluatedCounter')
    bars2 = ax.bar(N - width/2, ccp, width, label='CCP-Counter')

    # Make legend visible (and keep it from being clipped)
    ax.legend()

    # Formatting
    ax.set_xlabel('Number of Relations')
    ax.set_ylabel('Number of Join Pairs (Log Scale)')
    
    # Set Y-axis to logarithmic scale (crucial for this data)
    ax.set_yscale('log')
    
    plt.show()

if __name__ == "__main__":
    plot_chart(30)