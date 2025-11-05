/**
 * Utility functions for creating and updating charts in the fraud detection system
 */

// Function to create a transaction history line chart
function createTransactionHistoryChart(elementId, labels, counts, amounts) {
    const ctx = document.getElementById(elementId).getContext('2d');
    return new Chart(ctx, {
        type: 'line',
        data: {
            labels: labels,
            datasets: [
                {
                    label: 'Transactions',
                    data: counts,
                    backgroundColor: 'rgba(54, 162, 235, 0.2)',
                    borderColor: 'rgba(54, 162, 235, 1)',
                    borderWidth: 2,
                    tension: 0.4
                },
                {
                    label: 'Amounts ($)',
                    data: amounts,
                    backgroundColor: 'rgba(255, 99, 132, 0.2)',
                    borderColor: 'rgba(255, 99, 132, 1)',
                    borderWidth: 2,
                    tension: 0.4,
                    yAxisID: 'y1'
                }
            ]
        },
        options: {
            responsive: true,
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Transaction Count'
                    }
                },
                y1: {
                    position: 'right',
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Amount ($)'
                    },
                    grid: {
                        drawOnChartArea: false
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: 'Date'
                    }
                }
            }
        }
    });
}

// Function to create a category distribution doughnut chart
function createCategoryChart(elementId, labels, data) {
    const ctx = document.getElementById(elementId).getContext('2d');
    return new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels: labels,
            datasets: [{
                data: data,
                backgroundColor: [
                    'rgba(54, 162, 235, 0.7)',
                    'rgba(255, 99, 132, 0.7)',
                    'rgba(255, 206, 86, 0.7)',
                    'rgba(75, 192, 192, 0.7)',
                    'rgba(153, 102, 255, 0.7)',
                    'rgba(255, 159, 64, 0.7)',
                    'rgba(199, 199, 199, 0.7)'
                ],
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            plugins: {
                legend: {
                    position: 'right',
                }
            }
        }
    });
}

// Function to create a risk distribution histogram
function createRiskDistributionChart(elementId, data) {
    // Process data into bins (0-10%, 10-20%, etc.)
    const binLabels = ['0-10%', '10-20%', '20-30%', '30-40%', '40-50%', '50-60%', '60-70%', '70-80%', '80-90%', '90-100%'];
    const binCounts = Array(10).fill(0);
    
    data.forEach(prob => {
        // Convert probability to bin index (0-9)
        const binIndex = Math.min(Math.floor(prob * 10), 9);
        binCounts[binIndex]++;
    });
    
    const ctx = document.getElementById(elementId).getContext('2d');
    return new Chart(ctx, {
        type: 'bar',
        data: {
            labels: binLabels,
            datasets: [{
                label: 'Number of Transactions',
                data: binCounts,
                backgroundColor: function(context) {
                    const index = context.dataIndex;
                    const value = index / 10; // 0 to 1 range
                    
                    if (value < 0.3) return 'rgba(40, 167, 69, 0.7)'; // green
                    if (value < 0.7) return 'rgba(255, 193, 7, 0.7)'; // yellow
                    return 'rgba(220, 53, 69, 0.7)'; // red
                },
                borderColor: function(context) {
                    const index = context.dataIndex;
                    const value = index / 10; // 0 to 1 range
                    
                    if (value < 0.3) return 'rgba(40, 167, 69, 1)'; // green
                    if (value < 0.7) return 'rgba(255, 193, 7, 1)'; // yellow
                    return 'rgba(220, 53, 69, 1)'; // red
                },
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            scales: {
                y: {
                    beginAtZero: true,
                    title: {
                        display: true,
                        text: 'Number of Transactions'
                    }
                },
                x: {
                    title: {
                        display: true,
                        text: 'Fraud Risk Score'
                    }
                }
            },
            plugins: {
                title: {
                    display: true,
                    text: 'Distribution of Transaction Risk Scores'
                }
            }
        }
    });
}

// Function to update chart data
function updateChart(chart, labels, datasets) {
    chart.data.labels = labels;
    
    datasets.forEach((data, index) => {
        if (chart.data.datasets[index]) {
            chart.data.datasets[index].data = data;
        }
    });
    
    chart.update();
}

// Function to fetch chart data from API
function fetchChartData(endpoint, params = {}) {
    // Build query string from params
    const queryString = Object.keys(params)
        .map(key => `${encodeURIComponent(key)}=${encodeURIComponent(params[key])}`)
        .join('&');
    
    const url = endpoint + (queryString ? `?${queryString}` : '');
    
    return fetch(url)
        .then(response => {
            if (!response.ok) {
                throw new Error(`HTTP error! Status: ${response.status}`);
            }
            return response.json();
        })
        .catch(error => {
            console.error('Error fetching chart data:', error);
            throw error;
        });
}
