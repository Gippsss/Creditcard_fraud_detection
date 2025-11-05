/**
 * Dashboard functionality for the fraud detection system
 */

document.addEventListener('DOMContentLoaded', function() {
    // Period selector for transaction chart
    document.querySelectorAll('[data-period]').forEach(button => {
        button.addEventListener('click', function() {
            const period = this.dataset.period;
            
            // Remove active class from all buttons
            document.querySelectorAll('[data-period]').forEach(btn => {
                btn.classList.remove('active');
            });
            
            // Add active class to clicked button
            this.classList.add('active');
            
            // Fetch data for the selected period
            fetchChartData('/api/chart_data', { days: period })
                .then(data => {
                    // If we have existing chart objects defined in the global scope
                    if (window.transactionChart) {
                        updateChart(
                            window.transactionChart, 
                            data.transaction_dates, 
                            [data.transaction_counts, data.fraud_counts]
                        );
                    }
                    
                    if (window.categoryChart && data.categories && data.category_counts) {
                        updateChart(
                            window.categoryChart,
                            data.categories,
                            [data.category_counts]
                        );
                    }
                    
                    if (window.riskChart && data.probabilities) {
                        // Process probabilities into histogram bins
                        const binCounts = Array(10).fill(0);
                        data.probabilities.forEach(prob => {
                            const binIndex = Math.min(Math.floor(prob * 10), 9);
                            binCounts[binIndex]++;
                        });
                        
                        updateChart(window.riskChart, null, [binCounts]);
                    }
                })
                .catch(error => {
                    console.error('Error updating charts:', error);
                });
        });
    });
    
    // Initialize tooltips
    const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltipTriggerList.map(function (tooltipTriggerEl) {
        return new bootstrap.Tooltip(tooltipTriggerEl);
    });
});

// Function to format currency
function formatCurrency(amount) {
    return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: 'USD'
    }).format(amount);
}

// Function to format percentage
function formatPercentage(value) {
    return new Intl.NumberFormat('en-US', {
        style: 'percent',
        minimumFractionDigits: 1,
        maximumFractionDigits: 1
    }).format(value);
}

// Function to create risk badge
function createRiskBadge(riskScore) {
    let badgeClass = 'bg-success';
    let badgeText = 'Low Risk';
    
    if (riskScore >= 0.7) {
        badgeClass = 'bg-danger';
        badgeText = 'High Risk';
    } else if (riskScore >= 0.3) {
        badgeClass = 'bg-warning';
        badgeText = 'Medium Risk';
    }
    
    return `<span class="badge ${badgeClass}">${badgeText} (${formatPercentage(riskScore)})</span>`;
}

// Function to create a progress bar
function createRiskProgressBar(riskScore) {
    let barClass = 'bg-success';
    
    if (riskScore >= 0.7) {
        barClass = 'bg-danger';
    } else if (riskScore >= 0.3) {
        barClass = 'bg-warning';
    }
    
    const percentage = riskScore * 100;
    
    return `
        <div class="progress" style="height: 6px;">
            <div class="progress-bar ${barClass}" role="progressbar" 
                style="width: ${percentage}%"
                aria-valuenow="${percentage}" 
                aria-valuemin="0" aria-valuemax="100"></div>
        </div>
        <small class="text-muted">${percentage.toFixed(1)}%</small>
    `;
}
