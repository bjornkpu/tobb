// TOBB Financial Dashboard
// Main application logic

const DATA_PATH = '../data/exports/';

// Global state
const state = {
    balanceData: {},
    vendorData: {},
    intelligenceData: {},
    transactionData: {},
    activeTab: 'balance',
    selectedYears: new Set(),
    availableYears: [],
    charts: {},
    transactionFilter: null,
    simulation: {
        excluded: new Set(),
        baseTransactions: [],
        startingBalance: 0
    }
};

// Initialize app
document.addEventListener('DOMContentLoaded', init);

async function init() {
    restoreSidebarState();
    setupEventListeners();
    await loadAllData();
    handleRoute();
    updateLastUpdated();
}

// Event Listeners
function setupEventListeners() {
    // Sidebar toggle
    document.getElementById('sidebar-toggle')?.addEventListener('click', toggleSidebar);
    document.getElementById('mobile-menu-btn')?.addEventListener('click', toggleMobileSidebar);
    document.getElementById('sidebar-overlay')?.addEventListener('click', closeMobileSidebar);
    
    // Navigation
    document.querySelectorAll('.nav-item').forEach(link => {
        link.addEventListener('click', (e) => {
            e.preventDefault();
            const page = link.dataset.page;
            window.location.hash = page;
        });
    });
    
    // Hash change for navigation
    window.addEventListener('hashchange', handleRoute);

    // Balance page - year range slider
    document.getElementById('range-from')?.addEventListener('input', updateRangeSlider);
    document.getElementById('range-to')?.addEventListener('input', updateRangeSlider);

    // Vendors page
    document.getElementById('vendor-year-select')?.addEventListener('change', renderVendorsTab);
    document.getElementById('vendor-year-compare')?.addEventListener('change', renderVendorsTab);
    document.getElementById('vendor-top-select')?.addEventListener('change', renderVendorsTab);

    // Intelligence page
    document.getElementById('intelligence-year-select')?.addEventListener('change', renderIntelligenceTab);
    document.getElementById('intelligence-year-compare')?.addEventListener('change', renderIntelligenceTab);
    document.getElementById('contract-type-filter')?.addEventListener('change', renderIntelligenceTab);
    document.getElementById('vendor-search')?.addEventListener('input', renderIntelligenceTab);

    // Simulation page
    document.getElementById('run-simulation')?.addEventListener('click', runSimulation);
    document.getElementById('reset-simulation')?.addEventListener('click', resetSimulation);
    document.querySelectorAll('.exclude-contract').forEach(cb => {
        cb.addEventListener('change', updateSimulationExclusions);
    });
    document.getElementById('select-all-transactions')?.addEventListener('change', toggleAllTransactions);
    
    // Transaction filter
    document.getElementById('clear-transaction-filter')?.addEventListener('click', clearTransactionFilter);
}

// Sidebar functionality
function restoreSidebarState() {
    const sidebar = document.getElementById('sidebar');
    if (!sidebar) return;
    
    const isCollapsed = localStorage.getItem('sidebarCollapsed') === 'true';
    if (isCollapsed) {
        sidebar.classList.add('collapsed');
    }
}

function toggleSidebar() {
    const sidebar = document.getElementById('sidebar');
    if (!sidebar) return;
    
    sidebar.classList.toggle('collapsed');
    
    // Save state to localStorage
    const isCollapsed = sidebar.classList.contains('collapsed');
    localStorage.setItem('sidebarCollapsed', isCollapsed);
}

function toggleMobileSidebar() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebar-overlay');
    sidebar?.classList.toggle('mobile-open');
    overlay?.classList.toggle('active');
}

function closeMobileSidebar() {
    const sidebar = document.getElementById('sidebar');
    const overlay = document.getElementById('sidebar-overlay');
    sidebar?.classList.remove('mobile-open');
    overlay?.classList.remove('active');
}

// Routing
function handleRoute() {
    const hash = window.location.hash.slice(1) || 'balance';
    navigateToPage(hash);
}

function navigateToPage(pageName) {
    state.activeTab = pageName;
    
    // Update active nav item
    document.querySelectorAll('.nav-item').forEach(item => {
        item.classList.toggle('active', item.dataset.page === pageName);
    });
    
    // Update pages
    document.querySelectorAll('.page').forEach(page => {
        page.classList.toggle('active', page.id === `${pageName}-page`);
    });
    
    // Update page title
    const titles = {
        balance: 'Balance Trajectory',
        vendors: 'Top Vendors',
        intelligence: 'Vendor Intelligence',
        simulation: '2026 Simulation'
    };
    document.getElementById('page-title').textContent = titles[pageName] || pageName;
    
    // Close mobile sidebar on navigation
    closeMobileSidebar();
    
    // Render page content
    switch(pageName) {
        case 'balance':
            renderBalanceTab();
            break;
        case 'vendors':
            renderVendorsTab();
            break;
        case 'intelligence':
            renderIntelligenceTab();
            break;
        case 'simulation':
            renderSimulationTab();
            break;
    }
}

// Data Loading
async function loadAllData() {
    const years = Array.from({length: 11}, (_, i) => 2016 + i);
    state.availableYears = years;
    // Select only last 5 years by default (2022-2026)
    const lastFiveYears = years.slice(-5);
    state.selectedYears = new Set(lastFiveYears);
    
    // Load balance trajectories
    for (const year of years) {
        try {
            const data = await loadCSV(`${DATA_PATH}balance_trajectory_${year}.csv`);
            state.balanceData[year] = data;
        } catch (e) {
            console.warn(`Could not load balance_trajectory_${year}.csv`);
        }
    }
    
    // Load top vendors
    for (const year of years) {
        try {
            const data = await loadCSV(`${DATA_PATH}top_vendors_${year}.csv`);
            state.vendorData[year] = data;
        } catch (e) {
            console.warn(`Could not load top_vendors_${year}.csv`);
        }
    }
    
    // Load vendor intelligence (2021+)
    for (const year of years.filter(y => y >= 2021)) {
        try {
            const data = await loadCSV(`${DATA_PATH}vendor_intelligence_${year}.csv`);
            state.intelligenceData[year] = data;
        } catch (e) {
            console.warn(`Could not load vendor_intelligence_${year}.csv`);
        }
    }
    
    // Load transactions
    for (const year of years) {
        try {
            const data = await loadJSON(`../data/bronze/transactions_${year}.json`);
            state.transactionData[year] = data;
        } catch (e) {
            console.warn(`Could not load transactions_${year}.json`);
        }
    }
}

function loadCSV(path) {
    return new Promise((resolve, reject) => {
        Papa.parse(path, {
            download: true,
            header: true,
            dynamicTyping: true,
            skipEmptyLines: true,
            complete: results => resolve(results.data),
            error: error => reject(error)
        });
    });
}

function loadJSON(path) {
    return fetch(path).then(response => response.json());
}

// Balance Tab
function renderBalanceTab() {
    renderYearRangeSelectors();
    renderBalanceChart();
    renderBalanceStats();
    renderTransactionsTable();
}

function renderYearRangeSelectors() {
    const rangeFrom = document.getElementById('range-from');
    const rangeTo = document.getElementById('range-to');
    const labelsContainer = document.getElementById('range-labels');
    
    if (!rangeFrom || !rangeTo || !labelsContainer) return;
    
    // Set slider max to array length - 1 (for indexing)
    const maxIndex = state.availableYears.length - 1;
    rangeFrom.max = maxIndex;
    rangeTo.max = maxIndex;
    
    // Set default values (last 5 years: 2022-2026)
    const fromIndex = state.availableYears.length - 5;
    const toIndex = maxIndex;
    
    rangeFrom.value = fromIndex;
    rangeTo.value = toIndex;
    
    // Create year labels
    labelsContainer.innerHTML = state.availableYears.map((year, index) => {
        const position = (index / maxIndex) * 100;
        return `<span class="range-label" style="left: ${position}%">${year}</span>`;
    }).join('');
    
    updateRangeSlider();
}

function updateRangeSlider() {
    const rangeFrom = document.getElementById('range-from');
    const rangeTo = document.getElementById('range-to');
    const rangeFill = document.getElementById('range-fill');
    
    if (!rangeFrom || !rangeTo || !rangeFill) return;
    
    let fromIndex = parseInt(rangeFrom.value);
    let toIndex = parseInt(rangeTo.value);
    
    // Ensure from is not greater than to
    if (fromIndex > toIndex) {
        [fromIndex, toIndex] = [toIndex, fromIndex];
        rangeFrom.value = fromIndex;
        rangeTo.value = toIndex;
    }
    
    // Update visual fill
    const maxIndex = state.availableYears.length - 1;
    const fromPercent = (fromIndex / maxIndex) * 100;
    const toPercent = (toIndex / maxIndex) * 100;
    
    rangeFill.style.left = fromPercent + '%';
    rangeFill.style.width = (toPercent - fromPercent) + '%';
    
    // Update selected years
    const fromYear = state.availableYears[fromIndex];
    const toYear = state.availableYears[toIndex];
    
    state.selectedYears.clear();
    for (let year = fromYear; year <= toYear; year++) {
        if (state.availableYears.includes(year)) {
            state.selectedYears.add(year);
        }
    }
    
    updateSelectedYearsDisplay();
    renderBalanceChart();
    renderBalanceStats();
    renderTransactionsTable();
}

function updateSelectedYearsDisplay() {
    const label = document.getElementById('year-range-label');
    if (!label) return;
    
    const years = Array.from(state.selectedYears).sort();
    const count = years.length;
    
    if (count === 0) {
        label.textContent = 'Select Year Range:';
    } else if (count === 1) {
        label.textContent = 'Select Year Range: (1 year)';
    } else {
        label.textContent = `Select Year Range: (${count} years)`;
    }
}

function renderBalanceChart() {
    const canvas = document.getElementById('balance-chart');
    if (!canvas) return;
    
    // Destroy existing chart
    if (state.charts.balance) {
        state.charts.balance.destroy();
    }
    
    const ctx = canvas.getContext('2d');
    const datasets = [];
    const colors = [
        '#2563eb', '#7c3aed', '#10b981', '#f59e0b', '#ef4444',
        '#06b6d4', '#8b5cf6', '#14b8a6', '#f97316', '#ec4899'
    ];
    
    // Find date range for zero line
    const sortedYears = Array.from(state.selectedYears).sort();
    const minYear = sortedYears[0];
    const maxYear = sortedYears[sortedYears.length - 1];
    
    // Add zero line dataset first
    if (minYear && maxYear) {
        datasets.push({
            label: 'Zero Line',
            data: [
                { x: `${minYear}-01-01`, y: 0 },
                { x: `${maxYear}-12-31`, y: 0 }
            ],
            borderColor: '#64748b',
            borderWidth: 2,
            borderDash: [0],
            pointRadius: 0,
            tension: 0,
            order: 999 // Draw first (underneath other lines)
        });
    }
    
    // Calculate starting balance using known anchor point
    // Known: Jan 1, 2022 account balance was 1,494,348.03 NOK
    const KNOWN_BALANCE = 1494348.03;
    const KNOWN_YEAR = 2022;
    
    let startingBalance = 0;
    
    // If we're viewing data that includes or is after the known date, calculate backwards
    if (minYear >= KNOWN_YEAR) {
        // Start from known balance and work forwards to our start year
        startingBalance = KNOWN_BALANCE;
        for (let year = KNOWN_YEAR; year < minYear; year++) {
            const rawData = state.balanceData[year];
            if (rawData && rawData.length > 0) {
                const yearTotal = rawData.reduce((sum, row) => sum + (row.net_flow || 0), 0);
                startingBalance += yearTotal;
            }
        }
    } else if (maxYear >= KNOWN_YEAR) {
        // Range includes known year, calculate backwards from known year to our start
        startingBalance = KNOWN_BALANCE;
        for (let year = minYear; year < KNOWN_YEAR; year++) {
            const rawData = state.balanceData[year];
            if (rawData && rawData.length > 0) {
                const yearTotal = rawData.reduce((sum, row) => sum + (row.net_flow || 0), 0);
                startingBalance -= yearTotal;  // Subtract to go backwards
            }
        }
    } else {
        // All years before known year, calculate backwards from known point
        startingBalance = KNOWN_BALANCE;
        for (let year = maxYear + 1; year < KNOWN_YEAR; year++) {
            const rawData = state.balanceData[year];
            if (rawData && rawData.length > 0) {
                const yearTotal = rawData.reduce((sum, row) => sum + (row.net_flow || 0), 0);
                startingBalance -= yearTotal;  // Subtract to go backwards
            }
        }
    }
    
    // Build cumulative account balance line across all selected years
    const allDataPoints = [];
    for (const year of sortedYears) {
        const rawData = state.balanceData[year];
        if (!rawData || rawData.length === 0) continue;
        
        for (const row of rawData) {
            allDataPoints.push({
                date: `${year}-${String(row.month).padStart(2, '0')}-01`,
                net_flow: row.net_flow || 0
            });
        }
    }
    
    // Sort chronologically
    allDataPoints.sort((a, b) => a.date.localeCompare(b.date));
    
    // Calculate cumulative running balance (show balance AFTER each month)
    let runningBalance = startingBalance;
    const cumulativeBalanceData = [];
    
    for (const point of allDataPoints) {
        // Add this month's net flow
        runningBalance += point.net_flow;
        // Record balance after this month's transactions
        cumulativeBalanceData.push({
            x: point.date,
            y: runningBalance
        });
    }
    
    // Add cumulative account balance line
    if (cumulativeBalanceData.length > 0) {
        datasets.push({
            label: 'Cumulative Account Balance',
            data: cumulativeBalanceData,
            borderColor: '#10b981',
            backgroundColor: 'rgba(16, 185, 129, 0.1)',
            borderWidth: 3,
            tension: 0.1,
            pointRadius: 0,
            pointHoverRadius: 5,
            fill: false,
            order: 0
        });
    }
    
    // Add individual year lines (each starting from 0 for that year)
    let colorIndex = 0;
    for (const year of sortedYears) {
        const rawData = state.balanceData[year];
        if (!rawData || rawData.length === 0) continue;
        
        // Calculate cumulative balance from net_flow for this year only
        let cumulativeBalance = 0;
        const balanceData = [];
        
        for (const row of rawData) {
            // Add this month's net flow
            cumulativeBalance += (row.net_flow || 0);
            // Record balance after this month's transactions
            balanceData.push({
                x: `${year}-${String(row.month).padStart(2, '0')}-01`,
                y: cumulativeBalance
            });
        }
        
        datasets.push({
            label: year.toString(),
            data: balanceData,
            borderColor: colors[colorIndex % colors.length],
            backgroundColor: colors[colorIndex % colors.length] + '20',
            tension: 0.1,
            pointRadius: 2,
            pointHoverRadius: 5,
            order: colorIndex + 1
        });
        colorIndex++;
    }
    
    state.charts.balance = new Chart(ctx, {
        type: 'line',
        data: { datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                title: {
                    display: true,
                    text: 'Balance Trajectory Comparison',
                    font: { size: 16, weight: 'bold' }
                },
                legend: {
                    display: true,
                    position: 'top'
                },
                tooltip: {
                    callbacks: {
                        title: (context) => {
                            // Show month and year only, without day number
                            const date = new Date(context[0].parsed.x);
                            return date.toLocaleDateString('nb-NO', { year: 'numeric', month: 'long' });
                        },
                        label: (context) => {
                            return `${context.dataset.label}: ${formatCurrency(context.parsed.y)}`;
                        }
                    }
                }
            },
            scales: {
                x: {
                    type: 'time',
                    time: { unit: 'month' },
                    title: { display: true, text: 'Month' }
                },
                y: {
                    title: { display: true, text: 'Balance (NOK)' },
                    ticks: {
                        callback: value => formatCurrency(value)
                    }
                }
            },
            interaction: {
                intersect: false,
                mode: 'x'
            },
            onClick: (event, activeElements) => {
                if (activeElements.length > 0) {
                    const element = activeElements[0];
                    const datasetIndex = element.datasetIndex;
                    const index = element.index;
                    const dataset = state.charts.balance.data.datasets[datasetIndex];
                    const point = dataset.data[index];
                    
                    // Extract year and month from the date
                    const date = new Date(point.x);
                    const year = date.getFullYear();
                    const month = date.getMonth() + 1; // 0-indexed
                    
                    state.transactionFilter = { year, month };
                    renderTransactionsTable();
                }
            }
        }
    });
}

function renderBalanceStats() {
    const container = document.getElementById('balance-stats');
    const indicator = document.getElementById('stats-indicator');
    if (!container) return;
    
    const allStats = [];
    
    for (const year of Array.from(state.selectedYears).sort()) {
        const data = state.balanceData[year];
        if (!data || data.length === 0) continue;
        
        // Calculate cumulative balance
        const netFlows = data.map(row => row.net_flow || 0);
        const endBalance = netFlows.reduce((sum, flow) => sum + flow, 0);
        const totalIncome = data.reduce((sum, row) => sum + (row.income || 0), 0);
        const totalExpenses = data.reduce((sum, row) => sum + (row.expenses || 0), 0);
        
        allStats.push({
            year,
            netFlow: endBalance,
            totalIncome,
            totalExpenses
        });
    }
    
    // Show all stats
    container.innerHTML = allStats.map(s => `
        <div class="stat-card ${s.netFlow >= 0 ? 'success' : 'danger'}">
            <div class="stat-label">${s.year} Net Flow</div>
            <div class="stat-value">${formatCurrency(s.netFlow)}</div>
            <div class="stat-change">
                Income: ${formatCurrency(s.totalIncome)}<br>
                Expenses: ${formatCurrency(Math.abs(s.totalExpenses))}
            </div>
        </div>
    `).join('');
    
    // Hide indicator since we show all cards now
    if (indicator) {
        indicator.style.display = 'none';
    }
}

function renderTransactionsTable() {
    const tbody = document.getElementById('transactions-body');
    const filterInfo = document.getElementById('transaction-filter-info');
    const clearBtn = document.getElementById('clear-transaction-filter');
    
    if (!tbody) return;
    
    // Calculate starting balance using known anchor point
    // Known: Jan 1, 2022 account balance was 1,494,348.03 NOK
    const KNOWN_BALANCE = 1494348.03;
    const KNOWN_YEAR = 2022;
    const selectedYearsSorted = Array.from(state.selectedYears).sort((a, b) => a - b);
    
    let startingBalance = KNOWN_BALANCE;
    
    // If we have a month filter, calculate balance up to the START of that month
    if (state.transactionFilter) {
        const { year: filterYear, month: filterMonth } = state.transactionFilter;
        
        // Add all transactions from known year up to (but not including) the filtered month
        for (let year = KNOWN_YEAR; year <= filterYear; year++) {
            const transactions = state.transactionData[year];
            if (transactions) {
                for (const t of transactions) {
                    const tDate = new Date(t.date);
                    const tYear = tDate.getFullYear();
                    const tMonth = tDate.getMonth() + 1;
                    
                    // Include if before the filtered month
                    if (tYear < filterYear || (tYear === filterYear && tMonth < filterMonth)) {
                        startingBalance += t.balance;
                    }
                }
            }
        }
    } else {
        // No filter: calculate starting balance for the selected year range
        const minYear = selectedYearsSorted[0];
        const maxYear = selectedYearsSorted[selectedYearsSorted.length - 1];
        
        // If we're viewing data that includes or is after the known date, calculate forwards
        if (minYear >= KNOWN_YEAR) {
            // Start from known balance and work forwards to our start year
            for (let year = KNOWN_YEAR; year < minYear; year++) {
                const balanceData = state.balanceData[year];
                if (balanceData) {
                    for (const row of balanceData) {
                        startingBalance += (row.net_flow || 0);
                    }
                }
            }
        } else if (maxYear >= KNOWN_YEAR) {
            // Range includes known year, calculate backwards from known year to our start
            for (let year = minYear; year < KNOWN_YEAR; year++) {
                const balanceData = state.balanceData[year];
                if (balanceData) {
                    for (const row of balanceData) {
                        startingBalance -= (row.net_flow || 0);  // Subtract to go backwards
                    }
                }
            }
        } else {
            // All years before known year, calculate backwards from known point
            for (let year = maxYear + 1; year < KNOWN_YEAR; year++) {
                const balanceData = state.balanceData[year];
                if (balanceData) {
                    for (const row of balanceData) {
                        startingBalance -= (row.net_flow || 0);  // Subtract to go backwards
                    }
                }
            }
        }
    }
    
    // Get all transactions for selected years
    let allTransactions = [];
    for (const year of selectedYearsSorted) {
        const transactions = state.transactionData[year];
        if (transactions) {
            allTransactions = allTransactions.concat(transactions);
        }
    }
    
    // Apply filter if set
    if (state.transactionFilter) {
        const { year, month } = state.transactionFilter;
        const period = year * 100 + month;
        allTransactions = allTransactions.filter(t => t.period === period);
        
        if (filterInfo) {
            const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
            filterInfo.textContent = `Showing ${allTransactions.length} transactions from ${monthNames[month - 1]} ${year}`;
        }
        if (clearBtn) {
            clearBtn.style.display = 'block';
        }
    } else {
        if (filterInfo) {
            filterInfo.textContent = `Showing ${allTransactions.length} transactions from all selected years`;
        }
        if (clearBtn) {
            clearBtn.style.display = 'none';
        }
    }
    
    // Sort by date ascending
    allTransactions.sort((a, b) => new Date(a.date) - new Date(b.date));
    
    // Limit to first 100 transactions for performance
    const displayTransactions = allTransactions.slice(0, 100);
    
    if (displayTransactions.length === 0) {
        tbody.innerHTML = '<tr><td colspan="5" style="padding: 2rem; text-align: center; color: #94a3b8;">No transactions found</td></tr>';
        return;
    }
    
    // Calculate cumulative amounts starting from the balance before selected years
    let cumulative = startingBalance;
    tbody.innerHTML = displayTransactions.map(t => {
        const date = new Date(t.date);
        const dateStr = date.toLocaleDateString('no-NO', { year: 'numeric', month: 'short', day: 'numeric' });
        const supplier = t.supplierName || extractSupplierFromText(t.text);
        const amountClass = t.balance < 0 ? 'color: #ef4444;' : 'color: #10b981;';
        
        cumulative += t.balance;
        const cumulativeClass = cumulative < 0 ? 'color: #ef4444;' : 'color: #10b981;';
        
        return `
            <tr style="border-bottom: 1px solid #e2e8f0;">
                <td style="padding: 0.75rem; white-space: nowrap;">${dateStr}</td>
                <td style="padding: 0.75rem;">${supplier}</td>
                <td style="padding: 0.75rem; max-width: 300px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${t.text}">${t.text}</td>
                <td style="padding: 0.75rem; text-align: right; font-weight: 600; ${amountClass}">${formatCurrency(t.balance)}</td>
                <td style="padding: 0.75rem; text-align: right; font-weight: 600; ${cumulativeClass}">${formatCurrency(cumulative)}</td>
            </tr>
        `;
    }).join('');
    
    if (allTransactions.length > 100) {
        tbody.innerHTML += `<tr><td colspan="5" style="padding: 1rem; text-align: center; color: #64748b; font-size: 0.875rem;">Showing first 100 of ${allTransactions.length} transactions</td></tr>`;
    }
}

function clearTransactionFilter() {
    state.transactionFilter = null;
    renderTransactionsTable();
}

function extractSupplierFromText(text) {
    if (!text) return '(Unknown)';
    
    // Try to extract supplier name from common patterns
    const patterns = [
        /^([^,]+),/,  // "Company Name, rest of text"
        /Betaling\s+(?:Faktura:?\s*\d+\s+)?(.+?)(?:\s+Fakturanr|$)/i,  // "Betaling Faktura: 123 Company Name"
    ];
    
    for (const pattern of patterns) {
        const match = text.match(pattern);
        if (match && match[1]) {
            return match[1].trim();
        }
    }
    
    // If no pattern matches, return first part of text
    return text.split(',')[0].split('-')[0].trim().substring(0, 50);
}

// Vendors Tab
function renderVendorsTab() {
    const yearSelect = document.getElementById('vendor-year-select');
    const compareSelect = document.getElementById('vendor-year-compare');
    
    if (yearSelect && yearSelect.options.length === 0) {
        const availableYears = state.availableYears.filter(y => state.vendorData[y]);
        yearSelect.innerHTML = availableYears
            .map(y => `<option value="${y}" ${y === 2025 ? 'selected' : ''}>${y}</option>`)
            .join('');
        
        if (compareSelect) {
            compareSelect.innerHTML = '<option value="">None</option>' + availableYears
                .map(y => `<option value="${y}">${y}</option>`)
                .join('');
        }
    }
    
    const year1 = parseInt(yearSelect?.value || 2025);
    const year2Str = compareSelect?.value;
    const year2 = year2Str ? parseInt(year2Str) : null;
    const topN = document.getElementById('vendor-top-select')?.value || '15';
    
    const data1 = state.vendorData[year1] || [];
    const data2 = year2 ? (state.vendorData[year2] || []) : null;
    
    const displayData1 = topN === 'all' ? data1 : data1.slice(0, parseInt(topN));
    const displayData2 = data2 ? (topN === 'all' ? data2 : data2.slice(0, parseInt(topN))) : null;
    
    if (year2) {
        renderVendorsChartComparison(displayData1, displayData2, year1, year2);
        renderVendorsTableComparison(displayData1, displayData2, year1, year2);
    } else {
        renderVendorsChart(displayData1, year1);
        renderVendorsTable(displayData1);
    }
}

function renderVendorsChart(data, year) {
    const canvas = document.getElementById('vendors-chart');
    if (!canvas) return;
    
    if (state.charts.vendors) {
        state.charts.vendors.destroy();
    }
    
    const ctx = canvas.getContext('2d');
    const topData = data.slice(0, 15); // Chart shows max 15
    
    state.charts.vendors = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: topData.map(v => v.supplier),
            datasets: [{
                label: 'Total Spent (NOK)',
                data: topData.map(v => Math.abs(v.total)), // total is negative
                backgroundColor: '#2563eb',
                borderColor: '#1d4ed8',
                borderWidth: 1
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            indexAxis: 'y',
            plugins: {
                title: {
                    display: true,
                    text: `Top Vendors ${year}`,
                    font: { size: 16, weight: 'bold' }
                },
                legend: { display: false }
            },
            scales: {
                x: {
                    title: { display: true, text: 'Total Spent (NOK)' },
                    ticks: {
                        callback: value => formatCurrency(value)
                    }
                }
            }
        }
    });
}

function renderVendorsChartComparison(data1, data2, year1, year2) {
    const canvas = document.getElementById('vendors-chart');
    if (!canvas) return;
    
    if (state.charts.vendors) {
        state.charts.vendors.destroy();
    }
    
    const ctx = canvas.getContext('2d');
    
    // Get all unique suppliers from both years (top 15 combined)
    const suppliers1 = data1.slice(0, 15).map(v => v.supplier);
    const suppliers2 = data2.slice(0, 15).map(v => v.supplier);
    const allSuppliers = [...new Set([...suppliers1, ...suppliers2])];
    
    // Create lookup maps
    const map1 = Object.fromEntries(data1.map(v => [v.supplier, Math.abs(v.total)]));
    const map2 = Object.fromEntries(data2.map(v => [v.supplier, Math.abs(v.total)]));
    
    state.charts.vendors = new Chart(ctx, {
        type: 'bar',
        data: {
            labels: allSuppliers,
            datasets: [
                {
                    label: year1.toString(),
                    data: allSuppliers.map(s => map1[s] || 0),
                    backgroundColor: '#2563eb',
                    borderColor: '#1d4ed8',
                    borderWidth: 1
                },
                {
                    label: year2.toString(),
                    data: allSuppliers.map(s => map2[s] || 0),
                    backgroundColor: '#7c3aed',
                    borderColor: '#6d28d9',
                    borderWidth: 1
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            indexAxis: 'y',
            plugins: {
                title: {
                    display: true,
                    text: `Top Vendors Comparison: ${year1} vs ${year2}`,
                    font: { size: 16, weight: 'bold' }
                },
                legend: { display: true, position: 'top' }
            },
            scales: {
                x: {
                    title: { display: true, text: 'Total Spent (NOK)' },
                    ticks: {
                        callback: value => formatCurrency(value)
                    }
                }
            }
        }
    });
}

function renderVendorsTable(data) {
    const table = document.getElementById('vendors-table');
    if (!table) return;
    
    const yearSelect = document.getElementById('vendor-year-select');
    const currentYear = parseInt(yearSelect?.value || 2025);
    
    // Reset header to single year view with trend column
    table.querySelector('thead').innerHTML = `
        <tr>
            <th>Rank</th>
            <th>Supplier</th>
            <th>Total Spent</th>
            <th>Invoices</th>
            <th>Avg Invoice</th>
            <th>5-Year Trend</th>
        </tr>
    `;
    
    const tbody = table.querySelector('tbody');
    tbody.innerHTML = data.map((v, i) => {
        const total = Math.abs(v.total || 0);
        const count = v.tx_count || 0;
        const avg = count > 0 ? total / count : 0;
        
        // Get historical data for this vendor (last 5 years before current year)
        const trendData = getVendorTrend(v.supplier, currentYear);
        const sparkline = generateSparkline(trendData);
        
        return `
            <tr>
                <td>${i + 1}</td>
                <td>${v.supplier}</td>
                <td class="text-right font-mono">${formatCurrency(total)}</td>
                <td class="text-right">${count}</td>
                <td class="text-right font-mono">${formatCurrency(avg)}</td>
                <td class="sparkline-cell">${sparkline}</td>
            </tr>
        `;
    }).join('');
}

function getVendorTrend(supplierName, currentYear) {
    // Get last 5 years before current year
    const years = [];
    for (let i = 5; i >= 1; i--) {
        years.push(currentYear - i);
    }
    
    const trend = years.map(year => {
        const yearData = state.vendorData[year];
        if (!yearData) return 0;
        
        const vendor = yearData.find(v => v.supplier === supplierName);
        return vendor ? Math.abs(vendor.total || 0) : 0;
    });
    
    return trend;
}

function generateSparkline(data) {
    if (!data || data.length === 0 || data.every(v => v === 0)) {
        return '<span style="color: var(--text-secondary); font-size: 0.85rem;">No data</span>';
    }
    
    const width = 80;
    const height = 24;
    const padding = 2;
    
    const max = Math.max(...data, 1);
    const min = Math.min(...data);
    const range = max - min || 1;
    
    // Generate points
    const points = data.map((value, index) => {
        const x = padding + (index / (data.length - 1)) * (width - 2 * padding);
        const y = height - padding - ((value - min) / range) * (height - 2 * padding);
        return `${x},${y}`;
    }).join(' ');
    
    // Determine trend (up, down, stable)
    const firstHalf = data.slice(0, Math.ceil(data.length / 2)).reduce((a, b) => a + b, 0);
    const secondHalf = data.slice(Math.ceil(data.length / 2)).reduce((a, b) => a + b, 0);
    const trend = secondHalf > firstHalf * 1.1 ? 'up' : secondHalf < firstHalf * 0.9 ? 'down' : 'stable';
    
    const colors = {
        up: '#ef4444',      // red (spending increasing)
        down: '#10b981',    // green (spending decreasing)
        stable: '#64748b'   // gray (stable)
    };
    
    return `
        <svg width="${width}" height="${height}" style="display: inline-block; vertical-align: middle;">
            <polyline 
                points="${points}" 
                fill="none" 
                stroke="${colors[trend]}" 
                stroke-width="2" 
                stroke-linejoin="round"
            />
        </svg>
    `;
}

function renderVendorsTableComparison(data1, data2, year1, year2) {
    const table = document.getElementById('vendors-table');
    if (!table) return;
    
    // Get all unique suppliers
    const suppliers = new Set([...data1.map(v => v.supplier), ...data2.map(v => v.supplier)]);
    const map1 = Object.fromEntries(data1.map(v => [v.supplier, v]));
    const map2 = Object.fromEntries(data2.map(v => [v.supplier, v]));
    
    // Build comparison rows
    const rows = Array.from(suppliers).map(supplier => {
        const v1 = map1[supplier];
        const v2 = map2[supplier];
        const total1 = v1 ? Math.abs(v1.total || 0) : 0;
        const total2 = v2 ? Math.abs(v2.total || 0) : 0;
        const diff = total1 - total2;
        const diffPercent = total2 > 0 ? ((diff / total2) * 100) : 0;
        
        return {
            supplier,
            total1,
            total2,
            diff,
            diffPercent,
            count1: v1?.tx_count || 0,
            count2: v2?.tx_count || 0
        };
    }).sort((a, b) => b.total1 - a.total1);
    
    // Update table header
    table.querySelector('thead').innerHTML = `
        <tr>
            <th>Rank</th>
            <th>Supplier</th>
            <th>${year1} Total</th>
            <th>${year2} Total</th>
            <th>Difference</th>
            <th>Change %</th>
        </tr>
    `;
    
    // Update table body
    const tbody = table.querySelector('tbody');
    tbody.innerHTML = rows.map((r, i) => {
        const diffClass = r.diff > 0 ? 'text-danger' : r.diff < 0 ? 'text-success' : '';
        const arrow = r.diff > 0 ? '↑' : r.diff < 0 ? '↓' : '−';
        
        return `
            <tr>
                <td>${i + 1}</td>
                <td>${r.supplier}</td>
                <td class="text-right font-mono">${formatCurrency(r.total1)}</td>
                <td class="text-right font-mono">${formatCurrency(r.total2)}</td>
                <td class="text-right font-mono ${diffClass}">${arrow} ${formatCurrency(Math.abs(r.diff))}</td>
                <td class="text-right ${diffClass}">${r.diffPercent.toFixed(1)}%</td>
            </tr>
        `;
    }).join('');
}

// Intelligence Tab
function renderIntelligenceTab() {
    const yearSelect = document.getElementById('intelligence-year-select');
    const compareSelect = document.getElementById('intelligence-year-compare');
    
    if (yearSelect && yearSelect.options.length === 0) {
        const availableYears = Object.keys(state.intelligenceData).sort((a, b) => b - a);
        yearSelect.innerHTML = availableYears
            .map(y => `<option value="${y}" ${y === '2025' ? 'selected' : ''}>${y}</option>`)
            .join('');
        
        if (compareSelect) {
            compareSelect.innerHTML = '<option value="">None</option>' + availableYears
                .map(y => `<option value="${y}">${y}</option>`)
                .join('');
        }
    }
    
    const year1 = parseInt(yearSelect?.value || 2025);
    const year2Str = compareSelect?.value;
    const year2 = year2Str ? parseInt(year2Str) : null;
    
    let data1 = state.intelligenceData[year1] || [];
    let data2 = year2 ? (state.intelligenceData[year2] || []) : null;
    
    // Apply filters
    const contractType = document.getElementById('contract-type-filter')?.value;
    const searchTerm = document.getElementById('vendor-search')?.value?.toLowerCase();
    
    if (contractType && contractType !== 'all') {
        data1 = data1.filter(v => v.contract_type === contractType);
        if (data2) data2 = data2.filter(v => v.contract_type === contractType);
    }
    
    if (searchTerm) {
        data1 = data1.filter(v => v.supplier_name?.toLowerCase().includes(searchTerm));
        if (data2) data2 = data2.filter(v => v.supplier_name?.toLowerCase().includes(searchTerm));
    }
    
    if (year2 && data2) {
        renderIntelligenceTableComparison(data1, data2, year1, year2);
    } else {
        renderIntelligenceTable(data1);
    }
}

function renderIntelligenceTable(data) {
    const table = document.getElementById('intelligence-table');
    if (!table) return;
    
    // Reset header to single year view
    table.querySelector('thead').innerHTML = `
        <tr>
            <th>Supplier</th>
            <th>Total Spent</th>
            <th>Invoices</th>
            <th>Contract Type</th>
            <th>Avg Invoice</th>
            <th>First Invoice</th>
            <th>Last Invoice</th>
            <th>Months Active</th>
        </tr>
    `;
    
    const tbody = table.querySelector('tbody');
    tbody.innerHTML = data.map(v => `
        <tr>
            <td>${v.supplier_name}</td>
            <td class="text-right font-mono">${formatCurrency(v.total_spent)}</td>
            <td class="text-right">${v.invoice_count}</td>
            <td>
                <span style="padding: 0.25rem 0.75rem; border-radius: 4px; background: ${getContractTypeColor(v.contract_type)}; font-size: 0.85rem;">
                    ${v.contract_type || 'N/A'}
                </span>
            </td>
            <td class="text-right font-mono">${formatCurrency(v.avg_invoice_amount)}</td>
            <td>${v.first_invoice || 'N/A'}</td>
            <td>${v.last_invoice || 'N/A'}</td>
            <td class="text-right">${v.months_active || 'N/A'}</td>
        </tr>
    `).join('');
}

function renderIntelligenceTableComparison(data1, data2, year1, year2) {
    const table = document.getElementById('intelligence-table');
    if (!table) return;
    
    // Get all unique suppliers
    const suppliers = new Set([...data1.map(v => v.supplier_name), ...data2.map(v => v.supplier_name)]);
    const map1 = Object.fromEntries(data1.map(v => [v.supplier_name, v]));
    const map2 = Object.fromEntries(data2.map(v => [v.supplier_name, v]));
    
    // Build comparison rows
    const rows = Array.from(suppliers).map(supplier => {
        const v1 = map1[supplier];
        const v2 = map2[supplier];
        const total1 = v1?.total_spent || 0;
        const total2 = v2?.total_spent || 0;
        const diff = total1 - total2;
        const diffPercent = total2 > 0 ? ((diff / total2) * 100) : 0;
        
        return {
            supplier,
            v1,
            v2,
            total1,
            total2,
            diff,
            diffPercent
        };
    }).sort((a, b) => b.total1 - a.total1);
    
    // Update table header
    table.querySelector('thead').innerHTML = `
        <tr>
            <th>Supplier</th>
            <th>${year1} Total</th>
            <th>${year1} Invoices</th>
            <th>${year2} Total</th>
            <th>${year2} Invoices</th>
            <th>Difference</th>
            <th>Change %</th>
            <th>Contract Type</th>
        </tr>
    `;
    
    // Update table body
    const tbody = table.querySelector('tbody');
    tbody.innerHTML = rows.map(r => {
        const diffClass = r.diff > 0 ? 'text-danger' : r.diff < 0 ? 'text-success' : '';
        const arrow = r.diff > 0 ? '↑' : r.diff < 0 ? '↓' : '−';
        const contractType = r.v1?.contract_type || r.v2?.contract_type || 'N/A';
        
        return `
            <tr>
                <td>${r.supplier}</td>
                <td class="text-right font-mono">${r.v1 ? formatCurrency(r.total1) : '-'}</td>
                <td class="text-right">${r.v1?.invoice_count || '-'}</td>
                <td class="text-right font-mono">${r.v2 ? formatCurrency(r.total2) : '-'}</td>
                <td class="text-right">${r.v2?.invoice_count || '-'}</td>
                <td class="text-right font-mono ${diffClass}">${arrow} ${formatCurrency(Math.abs(r.diff))}</td>
                <td class="text-right ${diffClass}">${r.diffPercent.toFixed(1)}%</td>
                <td>
                    <span style="padding: 0.25rem 0.75rem; border-radius: 4px; background: ${getContractTypeColor(contractType)}; font-size: 0.85rem;">
                        ${contractType}
                    </span>
                </td>
            </tr>
        `;
    }).join('');
}

function getContractTypeColor(type) {
    const colors = {
        'Recurring': '#dcfce7',
        'Sporadic': '#fef3c7',
        'One-time': '#fee2e2'
    };
    return colors[type] || '#f1f5f9';
}

// Simulation Tab
async function renderSimulationTab() {
    // Load 2025 vendor intelligence if not already loaded
    if (!state.intelligenceData[2025]) {
        try {
            const data = await loadCSV(`${DATA_PATH}vendor_intelligence_2025.csv`);
            state.intelligenceData[2025] = data;
        } catch (e) {
            console.error('Could not load 2025 vendor intelligence for simulation');
            return;
        }
    }
    
    // Calculate 2026 starting balance by summing all net flows from 2016-2025
    let cumulativeBalance = 0;
    for (let year = 2016; year <= 2025; year++) {
        const yearData = state.balanceData[year];
        if (yearData && yearData.length > 0) {
            const yearTotal = yearData.reduce((sum, row) => sum + (row.net_flow || 0), 0);
            cumulativeBalance += yearTotal;
        }
    }
    
    // This gives us the cumulative change through 2025, which is the starting point for 2026
    state.simulation.startingBalance = cumulativeBalance;
    document.getElementById('starting-balance').value = state.simulation.startingBalance.toFixed(2);
    
    state.simulation.baseTransactions = state.intelligenceData[2025] || [];
    renderSimulationTransactionsTable();
}

function updateSimulationExclusions() {
    const excludedTypes = Array.from(document.querySelectorAll('.exclude-contract:checked'))
        .map(cb => cb.value);
    
    // Update excluded set based on contract types
    state.simulation.excluded.clear();
    state.simulation.baseTransactions.forEach((trans, idx) => {
        if (excludedTypes.includes(trans.contract_type)) {
            state.simulation.excluded.add(idx);
        }
    });
    
    renderSimulationTransactionsTable();
}

function renderSimulationTransactionsTable() {
    const tbody = document.querySelector('#simulation-transactions-table tbody');
    if (!tbody) return;
    
    tbody.innerHTML = state.simulation.baseTransactions.map((trans, idx) => {
        const excluded = state.simulation.excluded.has(idx);
        return `
            <tr class="${excluded ? 'excluded' : ''}">
                <td>
                    <input type="checkbox" class="transaction-checkbox" 
                        data-index="${idx}" ${!excluded ? 'checked' : ''}>
                </td>
                <td>${trans.supplier_name}</td>
                <td class="text-right font-mono">${formatCurrency(trans.total_spent)}</td>
                <td>
                    <span style="padding: 0.25rem 0.75rem; border-radius: 4px; background: ${getContractTypeColor(trans.contract_type)}; font-size: 0.85rem;">
                        ${trans.contract_type || 'N/A'}
                    </span>
                </td>
                <td>${trans.last_invoice || 'N/A'}</td>
            </tr>
        `;
    }).join('');
    
    // Add event listeners to checkboxes
    tbody.querySelectorAll('.transaction-checkbox').forEach(cb => {
        cb.addEventListener('change', e => {
            const idx = parseInt(e.target.dataset.index);
            if (e.target.checked) {
                state.simulation.excluded.delete(idx);
            } else {
                state.simulation.excluded.add(idx);
            }
            e.target.closest('tr').classList.toggle('excluded', !e.target.checked);
        });
    });
}

function toggleAllTransactions(e) {
    const checked = e.target.checked;
    if (checked) {
        state.simulation.excluded.clear();
    } else {
        state.simulation.baseTransactions.forEach((_, idx) => {
            state.simulation.excluded.add(idx);
        });
    }
    renderSimulationTransactionsTable();
}

function runSimulation() {
    const startingBalance = parseFloat(document.getElementById('starting-balance').value) || 0;
    
    // Calculate totals
    const includedTransactions = state.simulation.baseTransactions.filter((_, idx) => 
        !state.simulation.excluded.has(idx)
    );
    
    const totalExpenses = includedTransactions.reduce((sum, t) => sum + (t.total_spent || 0), 0);
    const avgMonthlyExpense = totalExpenses / 12;
    
    // Calculate average monthly income from 2025 data
    const balance2025 = state.balanceData[2025];
    let avgMonthlyIncome = 0;
    if (balance2025 && balance2025.length > 0) {
        const totalIncome = balance2025.reduce((sum, row) => sum + (row.income || 0), 0);
        avgMonthlyIncome = totalIncome / balance2025.length;
    }
    
    const avgMonthlyNetFlow = avgMonthlyIncome - avgMonthlyExpense;
    const projectedEndBalance = startingBalance + (avgMonthlyNetFlow * 12);
    
    // Get actual 2026 data for comparison
    const actual2026 = state.balanceData[2026];
    let actualEndBalance = null;
    if (actual2026 && actual2026.length > 0) {
        actualEndBalance = actual2026.reduce((sum, row) => sum + (row.net_flow || 0), 0);
    }
    
    // Render stats
    const statsContainer = document.getElementById('simulation-stats');
    if (statsContainer) {
        statsContainer.innerHTML = `
            <div class="stat-card">
                <div class="stat-label">Starting Balance</div>
                <div class="stat-value">${formatCurrency(startingBalance)}</div>
            </div>
            <div class="stat-card success">
                <div class="stat-label">Projected Income (2025 avg)</div>
                <div class="stat-value">${formatCurrency(avgMonthlyIncome * 12)}</div>
                <div class="stat-change">${formatCurrency(avgMonthlyIncome)}/month</div>
            </div>
            <div class="stat-card danger">
                <div class="stat-label">Projected Expenses</div>
                <div class="stat-value">${formatCurrency(totalExpenses)}</div>
                <div class="stat-change">${formatCurrency(avgMonthlyExpense)}/month • ${includedTransactions.length} transactions</div>
            </div>
            <div class="stat-card ${avgMonthlyNetFlow >= 0 ? 'success' : 'warning'}">
                <div class="stat-label">Net Monthly Flow</div>
                <div class="stat-value">${formatCurrency(avgMonthlyNetFlow)}</div>
            </div>
            <div class="stat-card ${projectedEndBalance >= startingBalance ? 'success' : 'danger'}">
                <div class="stat-label">Projected End Balance</div>
                <div class="stat-value">${formatCurrency(projectedEndBalance)}</div>
                ${actualEndBalance !== null ? `
                    <div class="stat-change">
                        Actual YTD: ${formatCurrency(startingBalance + actualEndBalance)} 
                        (${formatCurrency(Math.abs((startingBalance + actualEndBalance) - projectedEndBalance))} diff)
                    </div>
                ` : ''}
            </div>
        `;
    }
    
    // Render chart comparing simulated vs actual
    renderSimulationChart(startingBalance, avgMonthlyNetFlow, avgMonthlyIncome, avgMonthlyExpense, actual2026);
}

function renderSimulationChart(startingBalance, avgMonthlyNetFlow, avgMonthlyIncome, avgMonthlyExpense, actual2026) {
    const canvas = document.getElementById('simulation-chart');
    if (!canvas) return;
    
    if (state.charts.simulation) {
        state.charts.simulation.destroy();
    }
    
    const ctx = canvas.getContext('2d');
    
    // Get 2025 monthly pattern to apply to 2026 simulation
    const balance2025 = state.balanceData[2025];
    const simulatedData = [];
    
    if (balance2025 && balance2025.length > 0) {
        // Use actual 2025 monthly net flows to show realistic variation
        let cumulativeBalance = startingBalance;
        simulatedData.push({
            x: `2026-01-01`,
            y: cumulativeBalance
        });
        
        balance2025.forEach((row, index) => {
            // Apply 2025's monthly pattern
            const monthlyNetFlow = row.net_flow || 0;
            cumulativeBalance += monthlyNetFlow;
            simulatedData.push({
                x: `2026-${String(row.month).padStart(2, '0')}-01`,
                y: cumulativeBalance
            });
        });
    } else {
        // Fallback to linear projection if no 2025 data
        let cumulativeBalance = startingBalance;
        for (let month = 0; month <= 12; month++) {
            simulatedData.push({
                x: `2026-${String(month + 1).padStart(2, '0')}-01`,
                y: cumulativeBalance
            });
            cumulativeBalance += avgMonthlyNetFlow;
        }
    }
    
    // Actual 2026 data - calculate cumulative balance from starting balance
    const actualData = [];
    if (actual2026 && actual2026.length > 0) {
        let cumulative = startingBalance;
        actualData.push({
            x: `2026-01-01`,
            y: cumulative
        });
        actual2026.forEach(row => {
            cumulative += (row.net_flow || 0);
            actualData.push({
                x: `2026-${String(row.month).padStart(2, '0')}-01`,
                y: cumulative
            });
        });
    }
    
    const datasets = [
        {
            label: 'Simulated (2025 pattern)',
            data: simulatedData,
            borderColor: '#7c3aed',
            backgroundColor: '#7c3aed20',
            borderDash: [5, 5],
            tension: 0.1
        }
    ];
    
    if (actualData.length > 0) {
        datasets.push({
            label: 'Actual 2026',
            data: actualData,
            borderColor: '#2563eb',
            backgroundColor: '#2563eb20',
            tension: 0.1
        });
    }
    
    state.charts.simulation = new Chart(ctx, {
        type: 'line',
        data: { datasets },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
                title: {
                    display: true,
                    text: `2026 Balance Simulation (Using 2025 Monthly Pattern)`,
                    font: { size: 16, weight: 'bold' }
                },
                subtitle: {
                    display: true,
                    text: `Avg Income: ${formatCurrency(avgMonthlyIncome)}/mo • Avg Expenses: ${formatCurrency(avgMonthlyExpense)}/mo`,
                    font: { size: 12 }
                }
            },
            scales: {
                x: {
                    type: 'time',
                    time: { unit: 'month' },
                    title: { display: true, text: 'Month' }
                },
                y: {
                    title: { display: true, text: 'Balance (NOK)' },
                    ticks: {
                        callback: value => formatCurrency(value)
                    }
                }
            }
        }
    });
}

function resetSimulation() {
    state.simulation.excluded.clear();
    document.querySelectorAll('.exclude-contract').forEach(cb => cb.checked = false);
    document.getElementById('select-all-transactions').checked = true;
    
    // Calculate 2026 starting balance by summing all net flows from 2016-2025
    let cumulativeBalance = 0;
    for (let year = 2016; year <= 2025; year++) {
        const yearData = state.balanceData[year];
        if (yearData && yearData.length > 0) {
            const yearTotal = yearData.reduce((sum, row) => sum + (row.net_flow || 0), 0);
            cumulativeBalance += yearTotal;
        }
    }
    document.getElementById('starting-balance').value = cumulativeBalance.toFixed(2);
    
    document.getElementById('simulation-stats').innerHTML = '';
    if (state.charts.simulation) {
        state.charts.simulation.destroy();
        state.charts.simulation = null;
    }
    
    renderSimulationTransactionsTable();
}

// Utility Functions
function formatCurrency(value) {
    if (value === null || value === undefined) return 'N/A';
    return new Intl.NumberFormat('no-NO', {
        style: 'currency',
        currency: 'NOK',
        minimumFractionDigits: 0,
        maximumFractionDigits: 0
    }).format(value);
}

function updateLastUpdated() {
    const el = document.getElementById('last-updated');
    if (el) {
        el.textContent = new Date().toLocaleDateString('no-NO', {
            year: 'numeric',
            month: 'long',
            day: 'numeric'
        });
    }
}
