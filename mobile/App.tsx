import React from 'react';
import { StatusBar } from 'expo-status-bar';
import { NavigationContainer, DefaultTheme } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { AppProvider } from './src/context/AppContext';
import { WelcomeScreen } from './src/screens/WelcomeScreen';
import { WorksiteSetupScreen } from './src/screens/WorksiteSetupScreen';
import { ExcelUploadScreen } from './src/screens/ExcelUploadScreen';
import { WeatherOverviewScreen } from './src/screens/WeatherOverviewScreen';
import { DashboardScreen } from './src/screens/DashboardScreen';
import { TaskListScreen } from './src/screens/TaskListScreen';
import { TaskDetailsScreen } from './src/screens/TaskDetailsScreen';
import { ScheduleComparisonScreen } from './src/screens/ScheduleComparisonScreen';
import { colors } from './src/theme';
import type { RootStackParamList } from './src/types';

const Stack = createNativeStackNavigator<RootStackParamList>();
const theme = { ...DefaultTheme, colors: { ...DefaultTheme.colors, background: colors.canvas, card: colors.card, primary: colors.primary, text: colors.ink, border: colors.border } };

export default function App() {
  return (
    <SafeAreaProvider>
      <AppProvider>
        <NavigationContainer theme={theme}>
          <StatusBar style="dark" />
          <Stack.Navigator screenOptions={{ headerShadowVisible: false, headerStyle: { backgroundColor: colors.canvas }, headerTintColor: colors.primary, headerTitleStyle: { fontWeight: '800' }, contentStyle: { backgroundColor: colors.canvas } }}>
            <Stack.Screen name="Welcome" component={WelcomeScreen} options={{ headerShown: false }} />
            <Stack.Screen name="WorksiteSetup" component={WorksiteSetupScreen} options={{ title: 'Worksite' }} />
            <Stack.Screen name="ExcelUpload" component={ExcelUploadScreen} options={{ title: 'Upload schedule' }} />
            <Stack.Screen name="WeatherOverview" component={WeatherOverviewScreen} options={{ title: 'Weather' }} />
            <Stack.Screen name="Dashboard" component={DashboardScreen} options={{ title: 'Dashboard' }} />
            <Stack.Screen name="TaskList" component={TaskListScreen} options={{ title: 'Tasks' }} />
            <Stack.Screen name="TaskDetails" component={TaskDetailsScreen} options={{ title: 'Task analysis' }} />
            <Stack.Screen name="ScheduleComparison" component={ScheduleComparisonScreen} options={{ title: 'Schedule comparison' }} />
          </Stack.Navigator>
        </NavigationContainer>
      </AppProvider>
    </SafeAreaProvider>
  );
}
