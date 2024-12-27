"""
Fastapi app
"""

from fastapi import FastAPI, HTTPException, status, Depends
import pickle
from datetime import date, timedelta, datetime
import pandas as pd
from schemas import InputValidators
from utils import *
from authentication import Authenticate
from middlewares import APIKeyAuthMiddleware
from fastapi.security.api_key import APIKeyHeader
import numpy as np
import warnings
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI()

origins = [
            "*"
            ]


app.add_middleware(
   CORSMiddleware,
   allow_origins= origins,
   allow_credentials=True,
   allow_methods=["*"],
   allow_headers=["*"],
        )

warnings.filterwarnings("ignore")


plan_mapping = plan_type_mappings('datasets/no_of_payouts_dataset.csv')


description = f"""
`plan_type` is mapped to `plan_id` like such - \n
`{plan_mapping}`

`steps` should be between (1-3). 

`account_size` are 5000, 10000, 25000, 50000, 100000, 200000. Some might not be applicable for some plans.

`plan_id`, `steps` and `account_size` are optional. If you dont want to add a particular filter, just remove the key from the request body.
"""


# app = FastAPI()

app.add_middleware(APIKeyAuthMiddleware)
api_key = APIKeyHeader(name='x-api-key')



@app.post("/", dependencies=[Depends(Authenticate)], status_code=status.HTTP_200_OK)
async def test():
    return {"message": "server running!"}


@app.post('/no-of-payouts', dependencies=[Depends(Authenticate)], status_code=status.HTTP_200_OK,  description=description)
def no_of_payouts(data:InputValidators):
  
    model_filename = 'models/no_of_payouts_model.pkl'

    with open(model_filename, 'rb') as file:
        pipeline = pickle.load(file)
    
    current_date = date.today()

    start_date = data.start_date
    if start_date is np.nan: 
        start_date = current_date
        
    else: 
        start_date = pd.Timestamp(data.start_date).date()

    end_date = data.end_date
    if end_date is np.nan: 
        end_date = current_date
    else: 
        end_date = pd.Timestamp(data.end_date).date() 

    
    step = data.step
    account_size = data.account_size
    plan_id = data.plan_id

    primary_df, reverse_plan_type_mapping = load_data_no_of_payouts('datasets/no_of_payouts_dataset.csv')
    
    # reverse_plan_type_mapping = {0: 'Alpha pro', 1: 'Alpha One X', 2: 'Alpha One', 
    #                             3: 'Swing', 4: 'Scaling', 5: 'Alpha Three', 6: 'Alpha Pro'}

    
    if start_date > end_date:
        raise HTTPException(
                status_code=400, detail="start_date must be earlier than end_date"
            )
    else:
        filtered_df = primary_df[
            (primary_df['month_year'].dt.date >= start_date) &
            (primary_df['month_year'].dt.date <= end_date)
        ]
        today = datetime.today().date()
        tomorrow = today + timedelta(days=1)

        if start_date <= today and end_date > today:
            df1 = primary_df[
                (primary_df['month_year'].dt.date >= start_date) & 
                (primary_df['month_year'].dt.date <= today)
            ]
            
            secondary_df = load_synthetic_data_no_of_payouts('datasets/no_of_payouts_synthetic.csv')
            df2 = secondary_df[
                (secondary_df['month_year'].dt.date >= tomorrow) & 
                (secondary_df['month_year'].dt.date <= end_date)
            ]
            
            result = pd.concat([df1, df2], axis=0)
            filtered_df = result[
                (result['month_year'].dt.date >= start_date) &
                (result['month_year'].dt.date <= end_date)
            ]
        
        if filtered_df.empty:
            secondary_df = load_synthetic_data_no_of_payouts('datasets/no_of_payouts_synthetic.csv')
            filtered_df = secondary_df[
                (secondary_df['month_year'].dt.date >= start_date) &
                (secondary_df['month_year'].dt.date <= end_date)
            ]

            if filtered_df.empty:
                min_date_main = primary_df['month_year'].min().date()
                max_date_main = primary_df['month_year'].max().date()

                min_date_secondary = secondary_df['month_year'].min().date()
                max_date_secondary = secondary_df['month_year'].max().date()

                overall_min_date = min(min_date_main, min_date_secondary)
                overall_max_date = max(max_date_main, max_date_secondary)

                raise HTTPException(
                status_code=400, detail=f"selected dates are out of range. please select between {overall_min_date} and {overall_max_date}"
            )
    if not filtered_df.empty:
    
        if step != None:
            filtered_df = filtered_df[filtered_df['steps'] == step]

        if account_size!= None:
            filtered_df = filtered_df[filtered_df['account_size'] == account_size]

        if plan_id != None:
                   
            plan_type = reverse_plan_type_mapping.get(plan_id)
           
            if plan_type is not None:
                filtered_df = filtered_df[filtered_df['plan_id'] == plan_id]
            else:
                raise ValueError(f"Invalid plan_id: {plan_id}")

        
        if not filtered_df.empty:
            X_filtered = filtered_df.drop(columns=['approved_count'], errors='ignore')
            X_filtered['month_year'] = X_filtered['month_year'].map(pd.Timestamp.timestamp)

            predictions = pipeline.predict(X_filtered)

            filtered_df.loc[:, 'Predicted Approved Count'] = predictions.round(0).astype(int)
            filtered_df.loc[:, 'month_year'] = pd.to_datetime(filtered_df['month_year'], unit='s')


            filtered_df['plan_type'] = filtered_df['plan_id'].map(reverse_plan_type_mapping)

            filtered_df = filtered_df.sort_values(by=['month_year', 'steps', 'account_size'], ascending=True).reset_index(drop=True)
            filtered_df['date'] = pd.to_datetime(filtered_df['month_year']).dt.date

           
            filtered_df['Predicted Approved Count'] = filtered_df['Predicted Approved Count'].apply(lambda x: 0 if x < 0 else x)

            
            if end_date >= current_date:
                # Predictions for future dates
                
                new_df = filtered_df[['date', 'steps', 'account_size', 'plan_type', 'Predicted Approved Count']].reset_index(drop=True)
                aggregated_df = new_df.groupby('date').agg({
                        'Predicted Approved Count': 'sum'
                    }).reset_index()

            else:
                # Predictions
                new_df = filtered_df[['date', 'steps', 'account_size', 'plan_type', 'approved_count', 'Predicted Approved Count']].reset_index(drop=True)
                aggregated_df = new_df.groupby('date').agg({
                        'approved_count': 'sum',
                        'Predicted Approved Count': 'sum'
                    }).reset_index()

            aggregated_json= aggregated_df.to_dict(orient='records')
            return {"data" : aggregated_json} 

    
@app.post('/requested-payouts', dependencies=[Depends(Authenticate)], status_code=status.HTTP_200_OK, description=description)
def requested_payouts(data:InputValidators):
    model_filename = 'models/requested_payouts_model.pkl'

    with open(model_filename, 'rb') as file:
        pipeline = pickle.load(file)
    current_date = date.today()

    start_date = data.start_date

    if start_date is np.nan: 
        start_date = current_date
    else: 
        start_date = pd.Timestamp(data.start_date).date()
        

    end_date = data.end_date
    if end_date is np.nan: 
        end_date = current_date
        
    else: 
        end_date = pd.Timestamp(data.end_date).date() 

    step = data.step
    account_size = data.account_size
    plan_id = data.plan_id

    primary_df, reverse_plan_type_mapping = load_data_requested_payouts('datasets/requested_payouts_dataset.csv')
    
    # reverse_plan_type_mapping = {0: 'Alpha pro', 1: 'Alpha One X', 2: 'Alpha One', 
    #                             3: 'Swing', 4: 'Scaling', 5: 'Alpha Three', 6: 'Alpha Pro'}
    if start_date > end_date:
        raise HTTPException(
                status_code=400, detail="start_date must be earlier than end_date"
            )
    else:
        filtered_df = primary_df[
            (primary_df['month_year'].dt.date >= start_date) &
            (primary_df['month_year'].dt.date <= end_date)
        ]

        today = datetime.today().date()
        tomorrow = today + timedelta(days=1)

        if start_date <= today and end_date > today:
            df1 = primary_df[
                (primary_df['month_year'].dt.date >= start_date) & 
                (primary_df['month_year'].dt.date <= today)
            ]
            
            secondary_df = load_synthetic_data_requested_payouts('datasets/requested_payouts_synthetic.csv')
            df2 = secondary_df[
                (secondary_df['month_year'].dt.date >= tomorrow) & 
                (secondary_df['month_year'].dt.date <= end_date)
            ]
            
            result = pd.concat([df1, df2], axis=0)
            filtered_df = result[
                (result['month_year'].dt.date >= start_date) &
                (result['month_year'].dt.date <= end_date)
            ]
        
        if filtered_df.empty:
            secondary_df = load_synthetic_data_requested_payouts('datasets/requested_payouts_synthetic.csv')
            filtered_df = secondary_df[
                (secondary_df['month_year'].dt.date >= start_date) &
                (secondary_df['month_year'].dt.date <= end_date)
            ]

            if filtered_df.empty:
                min_date_main = primary_df['month_year'].min().date()
                max_date_main = primary_df['month_year'].max().date()

                min_date_secondary = secondary_df['month_year'].min().date()
                max_date_secondary = secondary_df['month_year'].max().date()

                overall_min_date = min(min_date_main, min_date_secondary)
                overall_max_date = max(max_date_main, max_date_secondary)

                raise HTTPException(
                status_code=400, detail=f"selected dates are out of range. please select between {overall_min_date} and {overall_max_date}"
            )
    if not filtered_df.empty:
    
        if step != None:
            filtered_df = filtered_df[filtered_df['steps'] == step]

        if account_size!= None:
            filtered_df = filtered_df[filtered_df['account_size'] == account_size]

        if plan_id != None:
                   
            plan_type = reverse_plan_type_mapping.get(plan_id)
            
            if plan_type is not None:
                filtered_df = filtered_df[filtered_df['plan_id'] == plan_id]
            else:
                raise ValueError(f"Invalid plan_id: {plan_id}")

        
        if not filtered_df.empty:
            X_filtered = filtered_df.drop(columns=[ 'requested_count', 'requested_payout'], errors='ignore')
            X_filtered['month_year'] = X_filtered['month_year'].map(pd.Timestamp.timestamp)

            predictions = pipeline.predict(X_filtered)

            filtered_df.loc[:, 'Predicted Requested Payout'] = predictions.round(0).astype(int)
            filtered_df.loc[:, 'month_year'] = pd.to_datetime(filtered_df['month_year'], unit='s')


            filtered_df['plan_type'] = filtered_df['plan_id'].map(reverse_plan_type_mapping)

            filtered_df = filtered_df.sort_values(by=['month_year', 'steps', 'account_size'], ascending=True).reset_index(drop=True)
            filtered_df['date'] = pd.to_datetime(filtered_df['month_year']).dt.date

            filtered_df['Predicted Requested Payout'] = filtered_df['Predicted Requested Payout'].apply(lambda x: 0 if x < 0 else x)
            
            if end_date >= current_date:
                # Predictions for future dates
                
                new_df = filtered_df[['date', 'steps', 'account_size', 'plan_type', 'Predicted Requested Payout']].reset_index(drop=True)
                aggregated_df = new_df.groupby('date').agg({
                        'Predicted Requested Payout': 'sum'
                    }).reset_index()

            else:
                # Predictions
                new_df = filtered_df[['date', 'steps', 'account_size', 'plan_type', 'requested_payout', 'Predicted Requested Payout']].reset_index(drop=True)
                aggregated_df = new_df.groupby('date').agg({
                        'requested_payout': 'sum',
                        'Predicted Requested Payout': 'sum'
                    }).reset_index()

            aggregated_json= aggregated_df.to_dict(orient='records')
            return {"data" : aggregated_json}


@app.post('/approved-payouts',  dependencies=[Depends(Authenticate)], status_code=status.HTTP_200_OK, description=description)
def approved_payouts(data:InputValidators):
    model_filename = 'models/approved_payouts_model.pkl'
    
    with open(model_filename, 'rb') as file:
        pipeline = pickle.load(file)
    current_date = date.today()
    start_date = data.start_date
    
    if start_date is np.nan: 
        start_date = current_date
    else: 
        start_date = pd.Timestamp(data.start_date).date()
        

    end_date = data.end_date
    if end_date is np.nan: 
        end_date = current_date
        
    else: 
        end_date = pd.Timestamp(data.end_date).date() 

    step = data.step
    account_size = data.account_size
    plan_id = data.plan_id
    
    primary_df, reverse_plan_type_mapping = load_data_approved_payouts('datasets/approved_payouts_dataset.csv')
    
    # reverse_plan_type_mapping = {0: 'Alpha pro', 1: 'Alpha One X', 2: 'Alpha One', 
    #                             3: 'Swing', 4: 'Scaling', 5: 'Alpha Three', 6: 'Alpha Pro'}
    
    if start_date > end_date:
        raise HTTPException(
                status_code=400, detail="start_date must be earlier than end_date"
            )
    else:
        filtered_df = primary_df[
            (primary_df['month_year'].dt.date >= start_date) &
            (primary_df['month_year'].dt.date <= end_date)
        ]
        today = datetime.today().date()
        tomorrow = today + timedelta(days=1)

        if start_date <= today and end_date > today:
            df1 = primary_df[
                (primary_df['month_year'].dt.date >= start_date) & 
                (primary_df['month_year'].dt.date <= today)
            ]
            
            secondary_df = load_synthetic_data_approved_payouts('datasets/approved_payouts_synthetic.csv')
            df2 = secondary_df[
                (secondary_df['month_year'].dt.date >= tomorrow) & 
                (secondary_df['month_year'].dt.date <= end_date)
            ]
            
            result = pd.concat([df1, df2], axis=0)
            filtered_df = result[
                (result['month_year'].dt.date >= start_date) &
                (result['month_year'].dt.date <= end_date)
            ]

        if filtered_df.empty:
            secondary_df = load_synthetic_data_approved_payouts('datasets/approved_payouts_synthetic.csv')
            filtered_df = secondary_df[
                (secondary_df['month_year'].dt.date >= start_date) &
                (secondary_df['month_year'].dt.date <= end_date)
            ]

            if filtered_df.empty:
                min_date_main = primary_df['month_year'].min().date()
                max_date_main = primary_df['month_year'].max().date()

                min_date_secondary = secondary_df['month_year'].min().date()
                max_date_secondary = secondary_df['month_year'].max().date()

                overall_min_date = min(min_date_main, min_date_secondary)
                overall_max_date = max(max_date_main, max_date_secondary)

                raise HTTPException(
                status_code=400, detail=f"selected dates are out of range. please select between {overall_min_date} and {overall_max_date}"
            )
    if not filtered_df.empty:
    
        if step != None:
            filtered_df = filtered_df[filtered_df['steps'] == step]

        if account_size!= None:
            filtered_df = filtered_df[filtered_df['account_size'] == account_size]

        if plan_id != None:
                   
            plan_type = reverse_plan_type_mapping.get(plan_id)
            
            if plan_type is not None:
                filtered_df = filtered_df[filtered_df['plan_id'] == plan_id]
            else:
                raise ValueError(f"Invalid plan_id: {plan_id}")

        
        if not filtered_df.empty:
            X_filtered = filtered_df.drop(columns=['approved_payout'], errors='ignore')
            X_filtered['month_year'] = X_filtered['month_year'].map(pd.Timestamp.timestamp)

            predictions = pipeline.predict(X_filtered)

            filtered_df.loc[:, 'Predicted Approved Payout'] = predictions.round(0).astype(int)
            filtered_df.loc[:, 'month_year'] = pd.to_datetime(filtered_df['month_year'], unit='s')


            filtered_df['plan_type'] = filtered_df['plan_id'].map(reverse_plan_type_mapping)

            filtered_df = filtered_df.sort_values(by=['month_year', 'steps', 'account_size'], ascending=True).reset_index(drop=True)
            filtered_df['date'] = pd.to_datetime(filtered_df['month_year']).dt.date

            filtered_df['Predicted Approved Payout'] = filtered_df['Predicted Approved Payout'].apply(lambda x: 0 if x < 0 else x)
            
            if end_date >= current_date:
               
                
                new_df = filtered_df[['date', 'steps', 'account_size', 'plan_type', 'Predicted Approved Payout']].reset_index(drop=True)
                aggregated_df = new_df.groupby('date').agg({
                        'Predicted Approved Payout': 'sum'
                    }).reset_index()

            else:
             
                new_df = filtered_df[['date', 'steps', 'account_size', 'plan_type', 'approved_payout', 'Predicted Approved Payout']].reset_index(drop=True)
                aggregated_df = new_df.groupby('date').agg({
                        'approved_payout': 'sum',
                        'Predicted Approved Payout': 'sum'
                    }).reset_index()

            aggregated_json= aggregated_df.to_dict(orient='records')
            return {"data" : aggregated_json}
        

if __name__ == "__main__":
    uvicorn.run(app, host="localhost", port=8000)