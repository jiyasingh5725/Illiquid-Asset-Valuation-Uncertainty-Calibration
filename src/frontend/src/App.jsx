import React, { useCallback, useEffect, useState } from 'react';
import Layout from './components/Layout';
import OverviewPage from './pages/OverviewPage';
import ValuationPage from './pages/ValuationPage';
import ReportPage from './pages/ReportPage';
import ModelPerformancePage from './pages/ModelPerformancePage';
import PortfolioPage from './pages/PortfolioPage';
import { api } from './services/api';

export default function App() {
  const [activePage, setActivePage] = useState('overview');
  const [health, setHealth] = useState(null);
  const [overview, setOverview] = useState(null);
  const [bonds, setBonds] = useState([]);
  const [performance, setPerformance] = useState(null);
  const [searchValue, setSearchValue] = useState('');
  const [liquidityFilter, setLiquidityFilter] = useState('');
  const [preselectedBond, setPreselectedBond] = useState(null);
  const [activeReport, setActiveReport] = useState(null);
  const [errorBanner, setErrorBanner] = useState('');

  const loadCoreData = useCallback(async () => {
    try {
      setErrorBanner('');
      const [h, ov, bRes, perf] = await Promise.all([
        api.getHealth(),
        api.getOverview(),
        api.getBonds({
          search: searchValue,
          liquidity_indicator: liquidityFilter,
          limit: 500,
        }),
        api.getModelPerformance(),
      ]);
      setHealth(h);
      setOverview(ov);
      setBonds(bRes.bonds || []);
      setPerformance(perf);

      if (!activeReport && ov?.latest_valuations?.length > 0) {
        const firstId = ov.latest_valuations[0].valuation_id;
        const rep = await api.getValuationReport(firstId);
        setActiveReport(rep);
      }
    } catch (err) {
      setErrorBanner(err.message || 'Unable to connect to BondIQ backend API.');
    }
  }, [searchValue, liquidityFilter, activeReport]);

  useEffect(() => {
    loadCoreData();
  }, [loadCoreData]);

  const handleValuateBond = (bond) => {
    setPreselectedBond(bond);
    setActivePage('valuation');
  };

  const handleReportGenerated = async (report) => {
    setActiveReport(report);
    setActivePage('report');
    try {
      const ov = await api.getOverview();
      setOverview(ov);
    } catch {
      // non-fatal refresh
    }
  };

  const handleOpenReportById = async (valuationId) => {
    try {
      const rep = await api.getValuationReport(valuationId);
      setActiveReport(rep);
      setActivePage('report');
    } catch (err) {
      setErrorBanner(err.message);
    }
  };

  return (
    <Layout activePage={activePage} onNavigate={setActivePage} health={health}>
      {errorBanner && (
        <div className="p-3 rounded-lg bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs">
          Backend API Notice: {errorBanner}
        </div>
      )}

      {activePage === 'overview' && (
        <OverviewPage
          overview={overview}
          bonds={bonds}
          searchValue={searchValue}
          onSearchChange={setSearchValue}
          liquidityFilter={liquidityFilter}
          onLiquidityFilterChange={setLiquidityFilter}
          onRefreshAll={loadCoreData}
          onValuateBond={handleValuateBond}
          onOpenReportById={handleOpenReportById}
        />
      )}

      {activePage === 'valuation' && (
        <ValuationPage
          bonds={bonds}
          preselectedBond={preselectedBond}
          onReportGenerated={handleReportGenerated}
        />
      )}

      {activePage === 'report' && (
        <ReportPage
          report={activeReport}
          onGoToValuation={() => setActivePage('valuation')}
        />
      )}

      {activePage === 'performance' && (
        <ModelPerformancePage performance={performance} />
      )}

      {activePage === 'portfolio' && (
        <PortfolioPage bonds={bonds} onOpenReportById={handleOpenReportById} />
      )}
    </Layout>
  );
}
