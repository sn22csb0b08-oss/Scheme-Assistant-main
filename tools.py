import json
import requests

class EligibilityChecker:
    """
    Tool for checking user eligibility against government schemes
    """
    
    def __init__(self):
        # Scheme database with eligibility criteria
        response = requests.get('http://127.0.0.1:5000/api/schemes').json()['schemes']
        print(response)
        self.schemes = response
    
    def check_eligibility(self, user_info):
        """
        Check which schemes the user is eligible for
        """
        eligible = []
        age = user_info.get('age', 0)
        income = user_info.get('income', 0)
        state = user_info.get('state', '').lower()
        category = user_info.get('category', 'General')
        gender = user_info.get('gender', '')
        
        for scheme_id, scheme in self.schemes.items():
            is_eligible = True
            eligibility = scheme['eligibility']
            
            # Check age criteria
            if 'age_max' in eligibility and age > eligibility['age_max']:
                is_eligible = False
            if 'age_min' in eligibility and age < eligibility['age_min']:
                is_eligible = False
            
            # Check income criteria
            if 'income_max' in eligibility and income > eligibility['income_max']:
                is_eligible = False
            
            # Check category criteria
            if 'category' in eligibility:
                if category not in eligibility['category']:
                    is_eligible = False
            
            # Check gender criteria
            if 'gender' in eligibility:
                if gender.lower() != eligibility['gender']:
                    is_eligible = False
            
            if is_eligible:
                eligible.append({
                    'id': scheme_id,
                    'name': scheme['name'],
                    'benefit': scheme['benefit'],
                    'priority': scheme['priority']
                })
        
        # Sort by priority
        eligible.sort(key=lambda x: x['priority'])
        
        return eligible


class SchemeRetriever:
    """
    Tool for retrieving detailed information about schemes
    """
    
    def __init__(self):
        self.scheme_details = {
            'PM-KISAN': {
                'full_name': 'Pradhan Mantri Kisan Samman Nidhi Yojana',
                'description': 'Income support scheme for farmers',
                'benefit': 'Rs. 6000 per year in 3 installments',
                'eligibility': 'Small and marginal farmers with cultivable land',
                'documents': ['Aadhaar card', 'Bank account', 'Land documents'],
                'application_process': 'Apply online at pmkisan.gov.in or through local agriculture office',
                'website': 'https://pmkisan.gov.in'
            },
            'AYUSHMAN_BHARAT': {
                'full_name': 'Ayushman Bharat Pradhan Mantri Jan Arogya Yojana',
                'description': 'Health insurance scheme for economically vulnerable families',
                'benefit': 'Health coverage up to Rs. 5 lakh per family per year',
                'eligibility': 'Families from socio-economic caste census list',
                'documents': ['Aadhaar card', 'Ration card', 'Income certificate'],
                'application_process': 'Visit nearest Ayushman Bharat center or apply at pmjay.gov.in',
                'website': 'https://pmjay.gov.in'
            },
            'UJJWALA': {
                'full_name': 'Pradhan Mantri Ujjwala Yojana',
                'description': 'Free LPG connection for women from BPL families',
                'benefit': 'Free LPG connection and first refill',
                'eligibility': 'Women from BPL families or economically weaker sections',
                'documents': ['Aadhaar card', 'BPL card/Income certificate', 'Address proof', 'Photo'],
                'application_process': 'Apply at nearest LPG distributor or online at pmuy.gov.in',
                'website': 'https://pmuy.gov.in'
            },
            'SUKANYA': {
                'full_name': 'Sukanya Samriddhi Yojana',
                'description': 'Savings scheme for girl child',
                'benefit': 'Tax-free savings with high interest rate',
                'eligibility': 'Girl child below 10 years',
                'documents': ['Birth certificate', 'Parent Aadhaar', 'Address proof'],
                'application_process': 'Open account at any post office or authorized bank',
                'website': 'https://www.nsiindia.gov.in'
            },
            'MUDRA_LOAN': {
                'full_name': 'Pradhan Mantri MUDRA Yojana',
                'description': 'Loans for micro and small business enterprises',
                'benefit': 'Loans up to Rs. 10 lakh without collateral',
                'eligibility': 'Small business owners, entrepreneurs',
                'documents': ['Business plan', 'Identity proof', 'Address proof', 'Bank statements'],
                'application_process': 'Apply at any bank or NBFC offering MUDRA loans',
                'website': 'https://www.mudra.org.in'
            },
            'APY': {
                'full_name': 'Atal Pension Yojana',
                'description': 'Pension scheme for unorganized sector workers',
                'benefit': 'Guaranteed pension of Rs. 1000-5000 per month after 60 years',
                'eligibility': 'Indian citizens between 18-40 years',
                'documents': ['Aadhaar card', 'Bank account', 'Mobile number'],
                'application_process': 'Apply through your bank or post office',
                'website': 'https://npscra.nsdl.co.in/atal-pension-yojana.php'
            },
            'PMAY': {
                'full_name': 'Pradhan Mantri Awas Yojana',
                'description': 'Housing for all scheme',
                'benefit': 'Subsidy on home loan interest or construction grant',
                'eligibility': 'Families without pucca house, income-based categories',
                'documents': ['Aadhaar card', 'Income certificate', 'Property documents', 'Bank account'],
                'application_process': 'Apply online at pmaymis.gov.in',
                'website': 'https://pmaymis.gov.in'
            },
            'BPL_RATION': {
                'full_name': 'Below Poverty Line Ration Card',
                'description': 'Subsidized food grains for economically weaker families',
                'benefit': 'Monthly quota of rice, wheat, sugar at subsidized rates',
                'eligibility': 'Families below poverty line',
                'documents': ['Aadhaar card', 'Income certificate', 'Address proof', 'Family photos'],
                'application_process': 'Apply at local civil supplies office or online portal',
                'website': 'State-specific website'
            },
            'SCHOLARSHIP_SC_ST': {
                'full_name': 'Post-Matric Scholarship for SC/ST Students',
                'description': 'Financial assistance for SC/ST students pursuing post-matriculation studies',
                'benefit': 'Scholarship covering tuition and maintenance allowance',
                'eligibility': 'SC/ST students studying in classes 11-12 or higher education',
                'documents': ['Caste certificate', 'Income certificate', 'Admission proof', 'Bank account', 'Aadhaar'],
                'application_process': 'Apply through National Scholarship Portal (scholarships.gov.in)',
                'website': 'https://scholarships.gov.in'
            },
            'PMSBY': {
                'full_name': 'Pradhan Mantri Suraksha Bima Yojana',
                'description': 'Accident insurance scheme',
                'benefit': 'Rs. 2 lakh accident death/disability coverage for Rs. 20/year',
                'eligibility': 'Indian citizens aged 18-70 with bank account',
                'documents': ['Bank account', 'Aadhaar card'],
                'application_process': 'Apply through your bank',
                'website': 'https://www.india.gov.in/spotlight/pradhan-mantri-suraksha-bima-yojana'
            }
        }
    
    def get_scheme_details(self, scheme_name, language='hindi'):
        """
        Retrieve detailed information about a specific scheme
        Returns raw details that LLM will format in target language
        """
        # Find matching scheme
        scheme_id = None
        for sid, details in self.scheme_details.items():
            if scheme_name.upper() in details['full_name'].upper() or sid.upper() in scheme_name.upper():
                scheme_id = sid
                break
        
        if not scheme_id:
            # Try partial match
            for sid, details in self.scheme_details.items():
                name_parts = details['full_name'].lower().split()
                user_parts = scheme_name.lower().split()
                if any(part in name_parts for part in user_parts):
                    scheme_id = sid
                    break
        
        if scheme_id:
            details = self.scheme_details[scheme_id]
            return json.dumps(details, ensure_ascii=False, indent=2)
        else:
            return json.dumps({
                'error': 'Scheme not found',
                'searched_for': scheme_name
            }, ensure_ascii=False)