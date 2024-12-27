from fastapi import FastAPI, Security, HTTPException
import pickle
from pydantic import Field
from datetime import date
import pandas as pd
from schemas import InputValidators
import json


def plan_type_mappings(filepath):
    """
    a function to get the plan_type mappings with the plan_id. you can use any one of the datasets of out the four to get this. 
    """
    df = pd.read_csv(filepath)
    
    if 'Unnamed: 0' in df.columns:
        df.drop(columns=['Unnamed: 0'], inplace=True)

    df['month_year'] = pd.to_datetime(df['month_year'], errors='coerce')

    plan_names = sorted(df['plan_type'].unique())
    mapped = {plan: idx for idx, plan in enumerate(plan_names, start=1)}
    # reverse_plan_type_mapping = {idx: plan for plan, idx in mapped.items()}
    return json.dumps(mapped)

# utils for no of payouts
def load_data_no_of_payouts(filepath):
    df = pd.read_csv(filepath)
    
    if 'Unnamed: 0' in df.columns:
        df.drop(columns=['Unnamed: 0'], inplace=True)

    df['month_year'] = pd.to_datetime(df['month_year'], errors='coerce')

    plan_names = sorted(df['plan_type'].unique())
    mapped = {plan: idx for idx, plan in enumerate(plan_names, start=1)}
    df['plan_id'] = df['plan_type'].map(mapped)
    reverse_plan_type_mapping = {idx: plan for plan, idx in mapped.items()}
    
    df.drop(['plan_type'], axis=1, inplace=True)

    columns_to_check = ['requested_count', 'approved_count', 'stage1_passed', 'stage1_failed', 'stage2_passed', 'stage2_failed']
    df.dropna(subset=columns_to_check, how='all', inplace=True)
    
    return df, reverse_plan_type_mapping

def load_synthetic_data_no_of_payouts(filepath):
    df = pd.read_csv(filepath)
    if 'Unnamed: 0' in df.columns:
        df.drop(columns=['Unnamed: 0'], inplace=True)
    # df.drop([ 'approved_payout', 'requested_payout'], axis=1, inplace=True)
    df['month_year'] = pd.to_datetime(df['month_year'], errors='coerce')
    return df



# utils for requested payouts
def load_data_requested_payouts(filepath):
    df = pd.read_csv(filepath)
    
    if 'Unnamed: 0' in df.columns:
        df.drop(columns=['Unnamed: 0'], inplace=True)

    df['month_year'] = pd.to_datetime(df['month_year'], errors='coerce')
    plan_names = sorted(df['plan_type'].unique())
    mapped = {plan: idx for idx, plan in enumerate(plan_names, start=1)}
    df['plan_id'] = df['plan_type'].map(mapped)
    reverse_plan_type_mapping = {idx: plan for plan, idx in mapped.items()}
    
    # plan_type_mapping = {
    #     'Alpha pro': 0, 'Alpha One X': 1, 'Alpha One': 2,
    #     'Swing': 3, 'Scaling': 4, 'Alpha Three': 5, 'Alpha Pro': 6
    # }
    # df['plan_id'] = df['plan_type'].map(plan_type_mapping)
    
    

    columns_to_check = [ 'approved_count',  'requested_count',
                    'stage1_passed', 'stage1_failed', 'stage2_passed', 'stage2_failed']
    df.dropna(subset=columns_to_check, how='all', inplace=True)
    df.fillna(0, inplace=True)

    df.drop(['plan_type', 'approved_payout',  'approved_count'], axis=1, inplace=True)
    # df.drop(['approved_count', 'requested_count', 'approved_payout'], axis=1, inplace=True)

    return df, reverse_plan_type_mapping

def load_synthetic_data_requested_payouts(filepath):
    df = pd.read_csv(filepath)
    if 'Unnamed: 0' in df.columns:
        df.drop(columns=['Unnamed: 0'], inplace=True)
    # df.drop([ 'approved_payout',  'approved_count'], axis=1, inplace=True)
    df['month_year'] = pd.to_datetime(df['month_year'], errors='coerce')
    return df


# utils for approved payouts 
def load_data_approved_payouts(filepath):
    df = pd.read_csv(filepath)
    
    if 'Unnamed: 0' in df.columns:
        df.drop(columns=['Unnamed: 0'], inplace=True)

    df['month_year'] = pd.to_datetime(df['month_year'], errors='coerce')
    plan_names = sorted(df['plan_type'].unique())
    mapped = {plan: idx for idx, plan in enumerate(plan_names, start=1)}
    df['plan_id'] = df['plan_type'].map(mapped)
    reverse_plan_type_mapping = {idx: plan for plan, idx in mapped.items()}


    # plan_type_mapping = {
    #     'Alpha pro': 0, 'Alpha One X': 1, 'Alpha One': 2,
    #     'Swing': 3, 'Scaling': 4, 'Alpha Three': 5, 'Alpha Pro': 6
    # }
    # df['plan_id'] = df['plan_type'].map(plan_type_mapping)
    
    columns_to_check = [ 'approved_count',  
                    'stage1_passed', 'stage1_failed', 'stage2_passed', 'stage2_failed']
    df.dropna(subset=columns_to_check, how='all', inplace=True)
    df.fillna(0, inplace=True)

    df.drop([ 'approved_count', 'plan_type'], axis=1, inplace=True)

    return df, reverse_plan_type_mapping

def load_synthetic_data_approved_payouts(filepath):
    df = pd.read_csv(filepath)
    if 'Unnamed: 0' in df.columns:
        df.drop(columns=['Unnamed: 0'], inplace=True)
    df['month_year'] = pd.to_datetime(df['month_year'], errors='coerce')
    return df

