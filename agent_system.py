import json
from tools import EligibilityChecker, SchemeRetriever

class GovernmentSchemeAgent:
    """
    Agentic AI system with Planner-Executor-Evaluator architecture
    Uses LLM for all language generation - NO hardcoded strings
    """
    
    def __init__(self, model, language='hindi'):
        self.model = model
        self.language = language
        self.state = 'GREETING'
        self.conversation_history = []
        self.user_info = {}
        self.eligible_schemes = []
        self.failed_attempts = []
        
        # Initialize tools
        self.eligibility_checker = EligibilityChecker()
        self.scheme_retriever = SchemeRetriever()
        
    def get_initial_greeting(self):
        """Generate initial greeting dynamically in the selected language"""
        prompt = f"""Generate a warm greeting message for a government scheme assistance chatbot in {self.language} language.

The message should:
1. Greet the user
2. Explain that you help users find government schemes they're eligible for
3. Ask for: age, state, and annual income
4. Be conversational and friendly

CRITICAL RULES:
- Write ONLY in {self.language} language
- Do NOT include any English text
- Do NOT provide translations
- Do NOT add explanatory notes in English
- Every single word must be in {self.language}

Response in {self.language} only:"""

        response = self.model.generate_content(prompt)
        self.state = 'COLLECTING_INFO'
        return response.text.strip()
    
    def process_user_input(self, user_message):
        """
        Main agent loop: Planner -> Executor -> Evaluator
        """
        self.conversation_history.append({
            'role': 'user',
            'content': user_message
        })
        
        # PLANNER: Decide what to do
        plan = self._plan(user_message)
        
        # EXECUTOR: Execute the plan
        result = self._execute(plan, user_message)
        
        # EVALUATOR: Check if we achieved our goal
        evaluation = self._evaluate(result)
        
        # Handle failures if needed
        if not evaluation['success']:
            result = self._handle_failure(evaluation, user_message)
        
        # Store response
        self.conversation_history.append({
            'role': 'assistant',
            'content': result['message']
        })
        
        return {
            'message': result['message'],
            'tools_used': result.get('tools_used', []),
            'reasoning': plan.get('reasoning', ''),
            'evaluation': evaluation,
            'state': self.state
        }
    
    def _plan(self, user_message):
        """
        PLANNER: Analyze user input and decide next action
        """
        planning_prompt = f"""You are a planning module. Analyze the conversation and decide the next action.

Current State: {self.state}
User Info: {json.dumps(self.user_info, ensure_ascii=False)}
Recent Conversation: {json.dumps(self.conversation_history[-4:], ensure_ascii=False)}
User's Message: {user_message}

Decide next action and return ONLY this JSON (no markdown, no extra text):
{{
    "action": "EXTRACT_INFO | CHECK_ELIGIBILITY | GET_DETAILS | CLARIFY | COMPLETE",
    "reasoning": "why this action",
    "missing_fields": ["list of missing info like age, state, income"]
}}

Actions:
- EXTRACT_INFO: User provided personal details
- CHECK_ELIGIBILITY: Have all info (age, state, income), need to check schemes
- GET_DETAILS: User asks about specific scheme
- CLARIFY: Message unclear or missing info
- COMPLETE: User wants to end

JSON only:"""

        try:
            response = self.model.generate_content(planning_prompt)
            plan_text = response.text.strip().replace('```json', '').replace('```', '').strip()
            
            if '{' in plan_text:
                start = plan_text.index('{')
                end = plan_text.rindex('}') + 1
                plan_text = plan_text[start:end]
            
            return json.loads(plan_text)
        except Exception as e:
            print(f"Planning error: {e}")
            return {'action': 'CLARIFY', 'reasoning': 'Planning failed', 'missing_fields': []}
    
    def _execute(self, plan, user_message):
        """
        EXECUTOR: Execute the planned action
        """
        action = plan.get('action', 'CLARIFY')
        tools_used = []
        
        if action == 'EXTRACT_INFO':
            return self._extract_and_respond(user_message)
        
        elif action == 'CHECK_ELIGIBILITY':
            tools_used.append('EligibilityChecker')
            self.eligible_schemes = self.eligibility_checker.check_eligibility(self.user_info)
            self.state = 'PROVIDING_DETAILS'
            
            message = self._generate_response_llm(
                f"Tell user they are eligible for these schemes: {json.dumps(self.eligible_schemes, ensure_ascii=False)}. List scheme names and ask which one they want details about.",
                self.language
            )
            
            return {'message': message, 'tools_used': tools_used}
        
        elif action == 'GET_DETAILS':
            tools_used.extend(['SchemeRetriever', 'LLM_Processing'])
            scheme_name = self._extract_scheme_name_llm(user_message)
            scheme_details = self.scheme_retriever.get_scheme_details(scheme_name, self.language)
            
            # Use LLM to format the response naturally
            message = self._generate_response_llm(
                f"Explain this scheme to user in conversational way: {scheme_details}. Also mention how to apply.",
                self.language
            )
            
            return {'message': message, 'tools_used': tools_used}
        
        elif action == 'CLARIFY':
            missing = plan.get('missing_fields', [])
            message = self._generate_response_llm(
                f"Politely ask user for missing information: {missing}. Current info: {json.dumps(self.user_info, ensure_ascii=False)}",
                self.language
            )
            return {'message': message, 'tools_used': []}
        
        else:  # COMPLETE
            self.state = 'COMPLETE'
            message = self._generate_response_llm(
                "Thank user for using the service and wish them well with their scheme application.",
                self.language
            )
            return {'message': message, 'tools_used': []}
    
    def _extract_and_respond(self, user_message):
        """Extract user info from message using LLM"""
        extraction_prompt = f"""Extract personal information from this message: "{user_message}"

Current info: {json.dumps(self.user_info, ensure_ascii=False)}

Return ONLY JSON (no markdown):
{{
    "age": number or null,
    "state": "state name" or null,
    "income": number or null,
    "category": "General/SC/ST/OBC" or null,
    "gender": "male/female/other" or null
}}"""

        try:
            response = self.model.generate_content(extraction_prompt)
            extracted_text = response.text.strip().replace('```json', '').replace('```', '').strip()
            
            if '{' in extracted_text:
                start = extracted_text.index('{')
                end = extracted_text.rindex('}') + 1
                extracted_text = extracted_text[start:end]
            
            extracted = json.loads(extracted_text)
            
            # Update user info with non-null values
            for key, value in extracted.items():
                if value is not None:
                    self.user_info[key] = value
            
            # Check if we have enough info
            has_required = 'age' in self.user_info and 'state' in self.user_info and 'income' in self.user_info
            
            if has_required:
                message = self._generate_response_llm(
                    f"Acknowledge you received: {json.dumps(self.user_info, ensure_ascii=False)}. Say you'll check which schemes they're eligible for.",
                    self.language
                )
                self.state = 'CHECKING_ELIGIBILITY'
            else:
                missing = [f for f in ['age', 'state', 'income'] if f not in self.user_info]
                message = self._generate_response_llm(
                    f"Acknowledge what you received, then ask for missing: {missing}",
                    self.language
                )
            
            return {'message': message, 'tools_used': ['LLM_Extraction']}
            
        except Exception as e:
            print(f"Extraction error: {e}")
            return {
                'message': self._generate_response_llm(
                    "Say you didn't understand clearly. Ask them to provide their age, state, and income again.",
                    self.language
                ),
                'tools_used': []
            }
    
    def _evaluate(self, result):
        """
        EVALUATOR: Check if execution was successful
        """
        evaluation_prompt = f"""Evaluate if this interaction was successful.

User Info Collected: {json.dumps(self.user_info, ensure_ascii=False)}
Current State: {self.state}
Response Generated: {result.get('message', '')[:200]}
Tools Used: {result.get('tools_used', [])}

Return ONLY JSON:
{{
    "success": true/false,
    "reason": "brief explanation",
    "next_suggested_state": "state name"
}}"""

        try:
            response = self.model.generate_content(evaluation_prompt)
            eval_text = response.text.strip().replace('```json', '').replace('```', '').strip()
            
            if '{' in eval_text:
                start = eval_text.index('{')
                end = eval_text.rindex('}') + 1
                eval_text = eval_text[start:end]
            
            return json.loads(eval_text)
        except:
            return {'success': True, 'reason': 'Fallback evaluation', 'next_suggested_state': self.state}
    
    def _handle_failure(self, evaluation, user_message):
        """Handle failures and contradictions"""
        self.failed_attempts.append({
            'message': user_message,
            'reason': evaluation.get('reason', 'Unknown'),
            'timestamp': len(self.conversation_history)
        })
        
        # Generate recovery response
        message = self._generate_response_llm(
            f"There was a problem: {evaluation.get('reason')}. Apologize and guide user on what information you need (age, state, income).",
            self.language
        )
        
        return {'message': message, 'tools_used': ['FailureRecovery']}
    
    def _extract_scheme_name_llm(self, user_message):
        """Extract scheme name from user message"""
        prompt = f"""User message: "{user_message}"
Available schemes: {json.dumps([s['name'] for s in self.eligible_schemes], ensure_ascii=False)}

Which scheme is user asking about? Return ONLY the scheme name, nothing else."""

        response = self.model.generate_content(prompt)
        return response.text.strip()
    
    def _generate_response_llm(self, instruction, language):
        """Generate natural language response using LLM"""
        prompt = f"""Generate a natural, conversational response in {language} language.

Instruction: {instruction}

CRITICAL RULES:
1. Write ONLY in {language} language - every single word
2. Do NOT include any English text whatsoever
3. Do NOT provide English translations
4. Do NOT add explanatory notes or labels in English
5. Be warm and helpful
6. Keep it conversational and brief
7. If you need to mention scheme names, keep them in their original form but explain in {language}

Your entire response must be in {language} only:"""

        response = self.model.generate_content(prompt)
        return response.text.strip()
    
    def get_state_summary(self):
        """Get current state for frontend"""
        return {
            'state': self.state,
            'user_info': self.user_info,
            'eligible_schemes_count': len(self.eligible_schemes),
            'failed_attempts': len(self.failed_attempts),
            'conversation_length': len(self.conversation_history)
        }