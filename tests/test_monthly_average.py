import unittest
from datetime import date
from monthly_average import coverage_months, monthly_basis, monthly_windows
from audit_finances import audit_monthly


class MonthlyAverageTest(unittest.TestCase):
    def test_calendar_windows_with_annual_expense_zero_months_and_accounts(self):
        periods=[dict(account=a,start=s,end=e) for a,s,e in [('A','2023-01-01','2024-06-15'),('A','2024-06-16','2024-12-31'),('B','2024-10-01','2024-12-31')]]
        rows=[dict(id=i,account='A',day=d,analysis_amounts=v,status=status,reviewed=True,cost=k,category=k)
              for i,(d,v,status,k) in enumerate([
                  ('2024-12-30',[120000,0,0,120000],'active',''),('2024-12-04',[0,120000,0,-120000],'active','Fixkosten'),
                  ('2024-11-15',[0,-12000,0,12000],'active','Fixkosten'),('2024-11-15',[0,0,50000,-50000],'active',''),
                  ('2024-10-15',[0,0,0,-90000],'active',''),('2024-12-04',[0,0,0,0],'excluded','')],1)]
        view=dict(accounts=['A','B'],periods=periods,tx=rows,costs=['Fixkosten']);view['monthly']=monthly_windows(view,date(2025,1,20))
        for n,w in view['monthly']['scopes']['A']['windows'].items():
            self.assertEqual((w['requested'],w['months'],w['complete'],w['provisional']),(n,n,n,False))
            self.assertEqual((w['income'],w['expense'],w['surplus']),(120000,108000,12000))
            self.assertEqual(w['expense']/w['months'],108000/n)
        both=view['monthly']['scopes']['']['windows'][12]
        self.assertEqual((both['requested'],both['complete'],both['months'],both['provisional']),(12,3,3,True))
        findings=[]; refs=[dict(r,values=r['analysis_amounts'],unreviewed=False) for r in rows]+[dict(id=7,account='B',day='2022-01-01',values=[0,0,0,0],category='',cost='',unreviewed=False)]
        view['tx'].append(dict(refs[-1],analysis_amounts=[0,0,0,0]))
        args=(view,refs,[(p['account'],p['start'],p['end']) for p in periods],{r['id'] for r in rows if r.get('status')=='active'},lambda *a,**kw:findings.append(a))
        self.assertEqual(len(audit_monthly(*args)),12);self.assertFalse(findings)
        both['expense']+=1;audit_monthly(*args);self.assertTrue(findings)

    def test_partial_observation_and_unknown_empty_month_are_different(self):
        partial=[dict(day='2025-03-02',status='active',reviewed=False)]
        result=monthly_basis(partial,{'2025-01'},'2025-01-01','2025-03-20')
        self.assertEqual(result,dict(requested=3,months=2,complete=1,provisional=True,unreviewed=1))
        self.assertEqual(monthly_basis([],set(),'2025-01-01','2025-01-31')['months'],0)

    def test_mid_month_boundaries_and_export_gaps_exclude_partial_months(self):
        today = date(2024, 8, 10)
        periods = [
            dict(account='mid_start', start='2024-05-10', end='2024-07-31'),
            dict(account='mid_end', start='2024-05-01', end='2024-07-15'),
            dict(account='gapped', start='2024-05-01', end='2024-06-14'),
            dict(account='gapped', start='2024-06-17', end='2024-07-31'),
            dict(account='adjacent', start='2024-05-01', end='2024-06-15'),
            dict(account='adjacent', start='2024-06-16', end='2024-07-31'),
        ]
        cov = coverage_months(
            periods,
            ['mid_start', 'mid_end', 'gapped', 'adjacent'],
            today,
        )
        self.assertEqual(cov['mid_start'], ['2024-06', '2024-07'])
        self.assertEqual(cov['mid_end'], ['2024-05', '2024-06'])
        self.assertEqual(cov['gapped'], ['2024-05', '2024-07'])
        self.assertEqual(cov['adjacent'], ['2024-05', '2024-06', '2024-07'])

        # An export running through month-end is still partial when `today` is mid-month.
        clamped = coverage_months(
            [dict(account='live', start='2024-05-01', end='2024-07-31')],
            ['live'],
            date(2024, 7, 20),
        )
        self.assertEqual(clamped['live'], ['2024-05', '2024-06'])

    def test_incomplete_coverage_across_year_boundary(self):
        today = date(2025, 2, 15)
        periods = [
            dict(account='A', start='2024-10-01', end='2024-12-15'),
            dict(account='A', start='2024-12-18', end='2025-02-10'),
            dict(account='B', start='2024-12-15', end='2025-01-31'),
        ]
        cov = coverage_months(periods, ['A', 'B'], today)
        self.assertEqual(cov['A'], ['2024-10', '2024-11', '2025-01'])
        self.assertEqual(cov['B'], ['2025-01'])

        tx = [
            dict(id=1, account='A', day='2024-11-12', analysis_amounts=[10000, 0, 0, 10000], status='active', reviewed=True, cost='', category=''),
            dict(id=2, account='A', day='2024-12-20', analysis_amounts=[0, 4000, 0, -4000], status='active', reviewed=True, cost='Fixkosten', category='Fixkosten'),
            dict(id=3, account='A', day='2025-01-08', analysis_amounts=[10000, 3000, 0, 7000], status='active', reviewed=True, cost='Fixkosten', category='Fixkosten'),
        ]
        view = dict(accounts=['A'], periods=periods[:2], tx=tx, costs=['Fixkosten'])
        result = monthly_windows(view, today)
        scope = result['scopes']['A']
        self.assertEqual(scope['covered'], ['2024-10', '2024-11', '2025-01'])

        w3 = scope['windows'][3]
        self.assertEqual((w3['start'], w3['end']), ('2024-11-01', '2025-01-31'))
        self.assertEqual((w3['requested'], w3['complete'], w3['months'], w3['provisional']), (3, 2, 3, True))

        # Without active observations in the gapped December month, `months` matches `complete`.
        only_excluded = [dict(day='2024-12-20', status='excluded', reviewed=True)]
        basis = monthly_basis(only_excluded, set(scope['covered']), '2024-11-01', '2025-01-31')
        self.assertEqual(basis, dict(requested=3, months=2, complete=2, provisional=True, unreviewed=0))

    def test_one_cent_negative_refund_partial_month_and_multi_account_aggregation(self):
        today = date(2025, 4, 10)
        periods = [
            dict(account='A', start='2025-01-01', end='2025-03-31'),
            dict(account='B', start='2025-02-01', end='2025-03-31'),  # partial coverage for Jan
        ]
        # Synthetic one-cent and classic binary-float-trap values (10c + 20c = 30c, refunds as negative expense)
        # across two accounts and multiple cost buckets, plus an active partial-month observation on B in Jan.
        rows = [
            dict(id=1, account='A', day='2025-01-05', analysis_amounts=[1, 0, 0, 1], status='active', reviewed=True, cost='', category='Einkommen / Gehalt'),
            dict(id=2, account='A', day='2025-01-10', analysis_amounts=[0, 10, 0, -10], status='active', reviewed=True, cost='Regelmäßig variabel', category='Alltag / Lebensmittel'),
            dict(id=3, account='A', day='2025-01-12', analysis_amounts=[0, 20, 0, -20], status='active', reviewed=True, cost='Regelmäßig variabel', category='Alltag / Lebensmittel'),
            dict(id=4, account='A', day='2025-02-03', analysis_amounts=[0, 1, 0, -1], status='active', reviewed=True, cost='Fixkosten', category='Wohnen / Miete'),
            dict(id=5, account='A', day='2025-02-14', analysis_amounts=[0, -5, 0, 5], status='active', reviewed=True, cost='Regelmäßig variabel', category='Alltag / Lebensmittel'),  # refund
            dict(id=6, account='A', day='2025-03-20', analysis_amounts=[0, 4, 0, -4], status='active', reviewed=True, cost='Unregelmäßig', category='Alltag / Shopping'),
            dict(id=7, account='B', day='2025-01-18', analysis_amounts=[2, 0, 0, 2], status='active', reviewed=True, cost='', category='Einkommen / Gehalt'),  # partial month observation
            dict(id=8, account='B', day='2025-02-19', analysis_amounts=[0, 1, 0, -1], status='active', reviewed=True, cost='Fixkosten', category='Wohnen / Miete'),
            dict(id=9, account='B', day='2025-03-25', analysis_amounts=[0, 99, 0, -99], status='active', reviewed=True, cost='Unregelmäßig', category='Alltag / Shopping'),
            dict(id=10, account='B', day='2025-03-26', analysis_amounts=[0, 0, 500, -500], status='active', reviewed=True, cost='', category='Finanzen / Sparen & Anlage'),
        ]
        costs = ['Fixkosten', 'Regelmäßig variabel', 'Unregelmäßig', 'Unklar']
        view = dict(accounts=['A', 'B'], periods=periods, tx=rows, costs=costs)
        monthly = monthly_windows(view, today)

        # Account A: all 3 months covered; exact integer cents with negative refund netted cleanly.
        w3_a = monthly['scopes']['A']['windows'][3]
        self.assertEqual((w3_a['requested'], w3_a['complete'], w3_a['months'], w3_a['provisional']), (3, 3, 3, False))
        self.assertIsInstance(w3_a['income'], int)
        self.assertIsInstance(w3_a['expense'], int)
        self.assertIsInstance(w3_a['surplus'], int)
        self.assertEqual((w3_a['income'], w3_a['expense'], w3_a['surplus']), (1, 30, -29))
        self.assertEqual(w3_a['costs'], {'Fixkosten': 1, 'Regelmäßig variabel': 25, 'Unregelmäßig': 4, 'Unklar': 0})
        self.assertEqual(sum(w3_a['costs'].values()), w3_a['expense'])

        # Account B: Jan is not fully covered, but has an active observation so months=3, complete=2, provisional=True.
        w3_b = monthly['scopes']['B']['windows'][3]
        self.assertEqual((w3_b['requested'], w3_b['complete'], w3_b['months'], w3_b['provisional']), (3, 2, 3, True))
        self.assertEqual((w3_b['income'], w3_b['expense'], w3_b['surplus']), (2, 100, -98))
        self.assertEqual(w3_b['costs'], {'Fixkosten': 1, 'Regelmäßig variabel': 0, 'Unregelmäßig': 99, 'Unklar': 0})

        # Combined scope '' equals exact integer-cent sum of A + B across every bucket.
        w3_all = monthly['scopes']['']['windows'][3]
        self.assertEqual((w3_all['requested'], w3_all['complete'], w3_all['months'], w3_all['provisional']), (3, 2, 3, True))
        self.assertEqual(w3_all['income'], w3_a['income'] + w3_b['income'])
        self.assertEqual(w3_all['expense'], w3_a['expense'] + w3_b['expense'])
        self.assertEqual(w3_all['surplus'], w3_a['surplus'] + w3_b['surplus'])
        self.assertEqual((w3_all['income'], w3_all['expense'], w3_all['surplus']), (3, 130, -127))
        for bucket in costs:
            self.assertEqual(w3_all['costs'][bucket], w3_a['costs'][bucket] + w3_b['costs'][bucket])
        self.assertEqual(sum(w3_all['costs'].values()), w3_all['expense'])

        # Documented average rounding expectation: totals stay exact integer cents and
        # per-month presentation divides by `months` and rounds at display time (130 / 3 = 43.33...c -> 43c = "0.43").
        self.assertEqual(round(w3_all['expense'] / w3_all['months']), 43)
        self.assertEqual(round(w3_all['surplus'] / w3_all['months']), -42)
        self.assertEqual(f"{round(w3_all['expense'] / w3_all['months']) / 100:.2f}", '0.43')
        self.assertEqual(f"{round(w3_all['surplus'] / w3_all['months']) / 100:.2f}", '-0.42')
